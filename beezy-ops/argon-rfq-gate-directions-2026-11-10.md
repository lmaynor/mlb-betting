# Argon RFQ gate directions — VERBATIM (Nov 10, 2026)

Session: Gemini notebook "Beezy fyi", chat https://gemini.google.com/app/4e025e26a9119f6e (created Nov 10, 2026 ~13:56 CT). Packet: ~/workspace/beezy/argon-packets/rfq-gate-directions-2026-11-10.md. Submitted after Luc's reprioritization: architecture/design consults before PR reviews.

DIRECTIONS

Candidate 1 (Config Defaults Alignment) — BUILD (with tighter bounded-pricing cap)

Precondition: Review and merge PR #212 (matching fixes: combo follow-up trade matcher resolved from the exchange, prop-index mislabel, known-unpriced soccer series) first so all replay and shadow evaluations run on corrected leg matching. Does NOT wait on Candidate 2 (same-player replay grade), the production shadow tape, or the in-flight long NBA parlay analysis; however, capping max_unpriced_legs = 3 serves as an immediate structural guard while the long-parlay study completes.

Exact Parameters / Config: In PricerConfig defaults, set allow_sgp = True (SGP ON) and max_unpriced_legs = 3 (replacing the shipped SGP = OFF, max_unpriced_legs = 0 defaults that reject 83% of the fully priced pool, while clamping the ad-hoc max_unpriced_legs = 16 replay override to the 2–3 leg band where bounded pricing earned +7.4c/contract rather than decaying to -1.0c at 16+ legs). Retain the hard rejection (or max_unpriced_legs = 0) on pure cross-game combos (-5.4c/contract) unless anchored by an SGP pair.

Pre-Registered Test: Re-run the Oct 16–Nov 1 settled-combo replay (ev/kalshi_rfq_replay.py, 169,186 settled combos) after merging PR #212 and PR #213 using PricerConfig() with zero CLI/script overrides, verifying that default config output matches the intended shadow configuration.

Metric: (a) Config parity check (0 parameter overrides in replay and recorder callers) and (b) day-clustered lay-at-market P&L (cents/contract) on the max_unpriced_legs <= 3 SGP population vs. the 4..16 unpriced-leg tail.

Threshold: Replay passes with 0 config overrides, quotes >= 80% of the previously measured SGP pool, and confirms day-clustered lay-at-market P&L >= +5.0c/contract on the capped (<= 3 unpriced legs) bounded-pricing cohort.

Judgment Date / Sample Size: November 11, 2026 (immediate offline replay across the 76,246 quote-pass combos in the Oct 16–Nov 1 corpus).

Kill Criterion: If the 1..3 unpriced-leg bounded-pricing cohort grades <= 0.0c/contract after PR #212 matching fixes, revert max_unpriced_legs default to 0 (strict full-leg pricing only) while keeping allow_sgp = True.

Candidate 2 (Same-Player Pairs at Measured Rho) — GRADE-FIRST (Offline Replay Before Config Promotion)

Precondition: PR #212 merged so prop-index mislabels do not corrupt same-player leg pairing. Must be graded in an isolated replay branch before enabling in the default shadow pricer config.

Exact Parameters / Config: Add a feature flag allow_same_player = True (default False until the grade passes) and populate the SGP same-player correlation table with the Nov 2 measured point estimates (scripts/kalshi_sgp_rho.py): rho = 0.70 for NBA pts x threes (realized lift 1.58x) and rho = 0.76 for NFL rec_yds x receptions (realized lift 1.40x vs. Kalshi implied ~1.53x), plus a conservative positive-dependence safety margin (+0.05 rho buffer or 95% upper confidence bound on lift) on any pair where realized lift exceeds Kalshi's average 1.53x charge. Keep all unmeasured same-player stat pairs hard-rejected.

Pre-Registered Test: Score the previously rejected 7.4% same-player subset (~5,642 combos in the 76,246 quote-pass pool from the Oct 16–Nov 1 settled replay) as a standalone lay population, reporting both lay-at-market P&L and simulated would-fill P&L at our bid.

Metric: Day-clustered mean lay-at-market P&L (cents/contract), simulated would-fill P&L (cents/contract), and realized-vs-predicted joint hit-rate calibration error across NBA and NFL same-player pairs.

Threshold: Promote allow_same_player = True to shadow defaults only if the isolated same-player cohort achieves day-clustered lay-at-market P&L >= +4.0c/contract with a 95% lower confidence bound >= -3.0c/contract, joint hit-rate calibration error within +/-2.0 percentage points, and would-fill P&L strictly better than the baseline -21.5c/contract.

Judgment Date / Sample Size: November 13, 2026 on the Oct 16–Nov 1 historical replay (~5,642 combos), followed by n = 200 settled same-player shadow quotes once the production shadow recorder is live.

Kill Criterion: Keep same-player pairs permanently hard-rejected (allow_same_player = False) for any stat pair where replay lay-at-market P&L is <= 0.0c/contract or where realized joint probability exceeds the Gaussian-copula priced probability by more than +1.5 percentage points (e.g., NBA pts x threes where 1.58x realized lift exceeds Kalshi's ~1.53x market lift).

Candidate 3 (Game-Line Staleness Gate 1500s -> 3600s) — GRADE-FIRST (Hold at 1500s; Grade by Age Bucket on Shadow Tape)

Precondition: Requires Luc to provision the read-only production Kalshi API key and Muse to stand up the production shadow RFQ recorder logging exact BestBook game-line snapshot ages (age_sec) at RFQ arrival. Do NOT widen the gate in config before age-bucket grading.

Exact Parameters / Config: Keep max_staleness_sec = 1500 in PricerConfig for both prop legs and game lines. In the shadow recorder/evaluator, log a shadow-only candidate price for RFQs containing game-line legs aged 1501s..3600s tagged with age_bucket = "1500_3600s" without admitting them to the standard quote-pass ledger.

Pre-Registered Test: Compare price-ratio CLV (against the T-15 minute closing game line), simulated adverse-selection fill rate, and settled lay P&L between the fresh game-line bucket (0..1500s) and the stale hourly-refresh bucket (1501..3600s) on the production shadow tape.

Metric: Paired difference in mean lay P&L (cents/contract) and simulated would-fill rate between 1501..3600s game legs and 0..1500s game legs.

Threshold: Promote game_line_max_staleness_sec = 3600 only if the 1501..3600s bucket degrades mean lay P&L by <= 1.5c/contract relative to 0..1500s, exhibits no statistically significant spike in would-fill rate (t-stat < 1.96, indicating retail takers are not sniping stale hourly BestBook game lines after steam moves), and maintains positive expected lay EV.

Judgment Date / Sample Size: 14 days after production shadow recorder launch or n = 500 settled shadow RFQs containing a 1501..3600s game-line leg, whichever comes first.

Kill Criterion: Permanently reject widening to 3600s if the 1501..3600s bucket shows simulated would-fill P&L worse than 0..1500s by > 2.0c/contract or an adverse-selection fill-rate multiplier >= 1.25x.

REJECTED OPTIONS

Hold All Three Candidates: Rejected because leaving shipped defaults at SGP = OFF and max_unpriced_legs = 0 perpetuates a silent config divergence between the tested pricer and the shipped defaults, blocking 83% of the fully priced pool and the only positive-expectation segment (+12.5c/contract on same-game combos).

Build All Three Immediately (Blindly Widening Game-Line Staleness 1500s -> 3600s and Enabling Same-Player Pairs Without Grading):

Why immediate staleness widening is rejected: Coverage, not gates, is 92% of leg rejections; loosening every leg gate combined buys only ~0.4% to 1.4% of demo quote rate (from 0.59% to ~1–2%). Meanwhile, our would-fill population already suffers severe adverse selection (-21.5c/contract), and the historical replay neutralized staleness—meaning the adverse-selection cost of quoting 25-to-60-minute-old game lines into breaking injury/lineup steam is completely unmeasured.

Why immediate same-player promotion without a replay grade is rejected: Same-player pairs (7.4% of the pool) have never been graded as a lay population, and in NBA pts x threes the measured realized lift (1.58x) actually exceeds Kalshi's average market lift (~1.53x), risking underpricing the tail if deployed before a historical replay check.

Keeping max_unpriced_legs = 16 When Aligning Defaults: Rejected because bounded pricing decays monotonically from +7.4c/contract at 2–3 legs to -1.0c/contract at 16+ legs (and +0.6c overall with CI [-5.1c, +6.6c]); aligning defaults to max_unpriced_legs = 3 captures the positive 2–3 leg band without importing the negative high-leg tail.

Loosening Edge Floor (3.5c -> 2.5c), ROI Floor (3% -> 2%), Longshot Cap (0.35 -> 0.45), Min-Books (2 -> 1), or Dispersion (0.08 -> 0.12): Rejected in full agreement with the audit. Lowering edge/ROI floors buys ~0.3pp of the pool while manufacturing fills inside the -21.5c would-fill cohort; raising the longshot cap to 0.45 admits cross-game combos (-5.4c) where mid-p leg fairs err low by up to +13 pts; and loosening min-books/dispersion buys virtually zero coverage.

MISSING EVIDENCE

In-Flight Long NBA Player-Prop Parlay Analysis: Needed to separate vig compounding, fair-bias compounding (+13 pt mid-p leg bias), and correlation decay across leg counts (4 to 16+ legs). Until this study finishes, max_unpriced_legs is capped at 3 in Direction 1 rather than 16.

Full Same-Player Pair Correlation Matrix and Per-Pair Sample Sizes: The packet reports rho = 0.70 (lift 1.58) for NBA pts x threes and rho = 0.76 (lift 1.40) for NFL rec_yds x receptions, but omits the remaining NBA/NFL/NHL same-player stat combinations (e.g., NBA pts x reb, pts x ast, reb x ast; NFL rush_yds x rush_tds, pass_yds x pass_tds) and their standard errors. Direction 2 requires the full pair-by-pair table from scripts/kalshi_sgp_rho.py.

Production Shadow Tape with Real-Time Arrival Timestamps: Does not exist yet because the production recorder awaits Luc provisioning a read-only production Kalshi API key. Without it, staleness decay (1500s vs. 3600s) and live RFQ order-flow toxicity outside the 2-day slate-concentrated historical fill sample (where 74% of the 450 fills occurred on two days) cannot be measured.

Stratification of the -21.5c Would-Fill Population (n=450) by Exact vs. Bounded Pricing and Leg Bias: The packet notes the would-fill cohort is 61% same-game and 74% concentrated on two days, but does not break down how much of the -21.5c loss comes from bounded unpriced legs (n_unpriced >= 1), mid-p leg fair underestimation (+13 pts), or pure cross-game combos.

Post-PR #212 / PR #213 Replay Baseline: Both PR #212 (combo follow-up trade matcher and prop-index mislabel fixes) and PR #213 (NCAA game-leg coverage 0% -> 63% via banked BettingPros) are open and unreviewed; their impact on the 4.0% fully priced rate and the -21.5c would-fill grade has not yet been tabulated.

EVIDENCE BASIS

Coverage vs. Gates (9:1 Ratio): On the 2,730-RFQ demo tape, 96.6% reject at REJ_COMBO_LEG_UNVALIDATED, of which ~92% are missing prices and ~8% are gate rejections (stale 399 legs, low books 101, dispersion ~0); loosening all leg gates lifts demo quote rate from 0.59% to only ~1–2%.

Production Replay Funnel (Oct 16–Nov 1, 169,186 combos): Only 4.0% are fully priced and 41.3% contain an uncovered-sport leg; within the 76,246 quote-pass pool, quote rate is 17.7%, the p <= 0.35 longshot cap kills 19.6%, hard same-player rejection kills 7.4%, and edge/ROI floors kill ~0.3% combined.

Shipped vs. Measured Config Divergence: Shipped defaults are SGP = OFF and max_unpriced_legs = 0, which refuse the 83% same-game share of the fully priced pool, whereas all measured runs used SGP = ON and max_unpriced_legs = 16.

Segment & Leg-Count Economics: Same-game combos grade +12.5c/contract [95% CI -2.4c, +17.7c] vs. cross-game -5.4c/contract; bounded pricing grades +0.6c [-5.1c, +6.6c] overall, decaying from +7.4c at 2–3 legs to -1.0c at 16+ legs; the n=450 would-fill population grades -21.5c/contract [CI -31.4c, +4.5c] with 74% of fills on two days.

Same-Player Correlation Measurements (Nov 2): NBA pts x threes measures rho = 0.70 (lift 1.58x) and NFL rec_yds x receptions measures rho = 0.76 (lift 1.40x) against Kalshi's ~1.53x market lift, with zero historical lay grading on same-player combos to date.

Staleness Mechanics: BestBook game lines refresh hourly against a 1500s staleness gate (~25 usable minutes/hour), and historical replays neutralized staleness, leaving the 1500s -> 3600s age window unmeasured until a read-only production Kalshi key enables the shadow recorder.
