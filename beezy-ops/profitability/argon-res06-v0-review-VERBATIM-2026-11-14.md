# Argon verbatim: RES-06 Snowberg Prelec v0 review (six gate rulings, all ADJUST) — ran 09:37-09:40 CT, Nov 14, 2026
# Chat: https://gemini.google.com/app/ffeeb3519c116e3b
# Packet: ~/workspace/beezy/argon-packets/snowberg-prelec-v0-review-2026-11-14.md
# Registry citation: RUL-20261114-res06-v0-review

Gate Rulings (RES-06 v0 Review)

1. Evidence Standard — ADJUST

Quote-level paired evidence is admissible for single-book and sparse-book ladder rungs (n_books < 3), because deep ladder rungs are single-book by market structure (292 of 7,350 exact-rung groups on Nov 8 had ≥2 books, yielding only 13 skewed LOO eval units across three NFL weeks) and build_consensus (ev/props.py) passes book_fair directly to LAD-02 on those rungs. However, naive quote-level tests treat correlated same-player rungs and same-game outcomes as independent; quote-level admissibility requires game-clustered standard errors / block bootstrap. The multi-book LOO path (n_books >= 3) remains gated until the multi-book skewed bank accrues n ≥ 250 LOO units across ≥15 game dates.

Exact Replacement Text (Bar 1 — Evidence Standard):

Bar 1 (Paired Log-Loss & Evidence Level): For sparse-book ladder rungs (n_books < 3), paired quote-level log-loss improvement over proportional de-vig is admissible and must achieve ΔLL < 0 with game-clustered p < 0.05 across n ≥ 1,000 skewed quotes and ≥35 game dates, evaluated on a frozen quote set defined by proportional fair (p_prop ≤ 0.35 or p_prop ≥ 0.65). For multi-book consensus paths (n_books >= 3, including lopsided main-line props), promotion requires leave-one-out (LOO) paired log-loss ΔLL < 0 (p < 0.05, game-clustered) once the banked LOO skewed sample reaches n ≥ 250 units across ≥15 game dates.

2. Calibration — ADJUST

The absolute ECE <= 0.015 threshold binds only on multi-book consensus fairs (n_books >= 3) or post-calibration model outputs, not on unaveraged single-book quotes where baseline proportional ECE sits at 0.0476 (0.0417 after Prelec) due to book-specific shade and inventory skew. On the tail decile (n ≈ 133–138, p̄ ≈ 0.13), a perfectly calibrated Bernoulli oracle has an expected finite-sample ECE noise floor of √[(2/π) p(1−p)/n] ≈ 0.023; thus the observed 0.0160 (ladders) and 0.0174 (pooled)—which cut proportional's 0.0305 tail error nearly in half—are within-noise passes, not genuine tail calibration failures.

Exact Replacement Text (Bar 2 — Calibration):

Bar 2 (Calibration): On multi-book consensus evaluations (n_books >= 3), require overall ECE ≤ 0.015 and tail-decile ECE ≤ 0.015. On single-book quote evaluations (n_books < 3), require: (a) strictly reduced overall calibration error relative to proportional (ECE_cand ≤ ECE_prop − 0.005); (b) tail-decile ECE_cand ≤ 0.020 (or 95% upper confidence bound ≤ 0.025) alongside ECE_tail,cand ≤ ECE_tail,prop − 0.010; and (c) tail-decile signed bias (ȳ − p̄_cand) ≥ −0.015 so longshots are never systematically over-priced.

3. Candidate Form — ADJUST (Option a: Two-Candidate Bake-Off)

Reject holding Prelec solely on theoretical aesthetics ((c)), and do not flip production blindly ((b)) before seeing Power's missing calibration and per-stat diagnostics. Parameter-free power devig (method="log" in mlb_core/odds/utils.py) beat fitted Prelec (α = 0.92) out-of-sample on the exact same eval set (0.3858 vs 0.3915 pooled; 0.3703 vs 0.3766 ladders) with zero fitted corpus parameters. Run a fast, head-to-head bake-off between Power (log) and Prelec (α) on the frozen skewed ladder panel before touching any production default.

Exact Replacement Text (Candidate Selection Rule):

Candidate Bake-Off & Deciding Evidence: Score method="log" (parameter-free power devig) against method="prelec" (out-of-sample fit α) on the identical frozen skewed ladder panel (n ≥ 1,300 existing quotes plus banked Nov 13–24 NFL/NBA/NHL ladder snapshots). Adopt Power (log) if it achieves game-clustered ΔLL_power−prelec ≤ 0 (p < 0.05 vs proportional), clears adjusted Bar 2 (ECE_overall <= ECE_prop - 0.005, ECE_tail <= 0.020, signed tail bias ≥ −0.015), and degrades no individual continuous stat (n ≥ 50) by > +0.003 nats vs proportional. Adopt Prelec only if Power violates a calibration or per-stat guardrail that Prelec passes.

4. ROI Bar — ADJUST

Drop the unpowered LOO ROI bar (2 vs 4 bets) for the de-vig gate: a de-vig transform is a probability estimator (book_fair), not a bet-selection rule, and single-book quote simulation against a book's own fair triggers zero bets by construction (fair < implied_prob whenever hold > 0). Replace it with a Tail Over-Confidence Guardrail (blocking phantom +EV longshots) plus a Shadow-Board CLV Audit once multi-book shadow triggers accrue.

Exact Replacement Text (Bar 3 — Edge-Distortion & Downstream Guardrail):

Bar 3 (Edge-Distortion & Shadow CLV Guardrail): Replace the unpowered LOO ROI gate with: (a) No Phantom Longshot EV: signed calibration bias (ȳ − p̄_fair) must be ≥ −0.015 in both the tail decile (p_fair ≤ 0.20) and the [0.20, 0.35] skewed band; and (b) Shadow-Board CLV Parity: log candidate book_fair alongside proportional in shadow for 14 days; across any downstream soft-layer plays triggered at the 3–12pp gate with disp <= 0.06 (n ≥ 100 settled shadow triggers), mean price-ratio CLV (clv_pct_from_prices) must not degrade relative to proportional by more than -0.25pp.

5. Scope — ADJUST

Nothing merges to production defaults today pending the two-candidate bake-off. Once a winner clears Bars 1–3, promotion scope is strictly skewed continuous-stat ladder markets only (pass_yds, rec_yds, receptions, rush_yds, plus analogous NBA/NHL continuous stat ladders once verified), explicitly excluding discrete integer TD ladders (pass_tds, which degraded +0.0103 at n = 38, and anytime_td), lopsided main-line props (diff = 0.0000, p = 0.99, n = 28), and first-scorer markets (0 banked price files).

Exact Replacement Text (Production Scope):

Promotion Scope: Keep all production defaults unchanged until the Power vs. Prelec bake-off clears Bars 1–3. Upon clearance, enable the winning devig method only on non-modal / alternate ladder rungs with skewed fair probabilities (p ≤ 0.35 or p ≥ 0.65) for continuous player stats (pass_yds, rec_yds, receptions, rush_yds). Keep method="proportional" locked on: (1) discrete touchdown ladders (pass_tds, anytime_td) until n ≥ 150 ladder units per stat confirm ΔLL < 0; (2) modal main-line props until n ≥ 300 skewed LOO units accrue; and (3) NFL/NBA first-scorer markets until DEC-08 price banking captures n ≥ 250 priced events.

6. Novig Concentration — ADJUST

Because 1,267 of 1,380 eval quotes (91.8%) are Novig ladder rows (diff = -0.0047) while the remaining 113 non-Novig quotes (mostly 0.5-line props at traditional books) net to ~0, the empirical proof is specifically an exchange-ladder correction, not yet a proven universal cross-book law. Keep mlb_core/odds/utils.py book-agnostic (pure mathematical transforms), but restrict the ev/props.py / LAD-02 ladder devig routing to an explicit book allowlist (LADDER_DEVIG_BOOKS = {"novig"}) until other ladder-quoting books (ProphetX, bet365, FanDuel) accrue n ≥ 200 skewed ladder quotes each showing ΔLL < 0.

Exact Replacement Text (Book Allowlist & Live Monitoring):

Book Routing & Drift Monitoring: Keep mlb_core/odds/utils.py free of book-specific branching, and gate the non-proportional ladder devig in ev/props.py behind LADDER_DEVIG_BOOKS = {"novig"} (expandable per book only after n ≥ 200 banked skewed ladder quotes show game-clustered ΔLL < 0). Run a daily shadow monitor comparing rolling 14-day paired log-loss and signed tail calibration (ȳ − p̄_fair) against proportional by (book, sport, stat); automatically alert and revert a (book, stat) slice to proportional if rolling 14-day signed tail bias breaches -0.020 (n ≥ 100) or rolling paired ΔLL exceeds +0.002 (n ≥ 150).

Methodological Defects Flagged in the Spike Record

Unclustered Inference Across Correlated Ladder Rungs & Games: Treating 1,323 ladder rungs across 86 total games (~43 eval games) as independent observations inflates statistical significance (p = 7.4e-08 paired t, p = 4.0e-56 Wilcoxon). Multiple rungs for the same (game, player, stat) are monotone step functions of a single realized stat, and players within a game share game-script variance; all p-values and confidence intervals must be clustered by game_id.

Incomplete Diagnostic Reporting for Power (log) Devig: The spike reports Power's headline log-loss (0.3858 pooled, 0.3703 ladders) beating fitted Prelec (0.3915, 0.3766), but omits Power's overall ECE, tail-decile ECE, per-stat log-loss, and game-clustered p-value.

Hold-Coupling in Inverse-Then-Normalize Prelec: Applying w⁻¹(q_i) = exp(−(−ln q_i)^(1/α)) to raw vig-inclusive implied probabilities q_i (∑ q_i = 1 + hold) before normalizing couples the nonlinear distortion to the book's hold. Because hold varies across rungs and books, a single α on unnormalized q_i conflates hold size with favorite-longshot distortion—which also explains why Power devig (∑ q_i^k = 1, which scales automatically with each quote's hold) outperformed fixed-α Prelec.

Frozen Skew Mask Hygiene: Bar 1 specifies p ≤ 0.35 or p ≥ 0.65; confirm the evaluation slice is frozen on proportional fair (p_prop) rather than filtered separately per method so proportional, Prelec, and Power are scored on the exact same quote rows.

Bottom line (Argon's closing paragraph, verbatim): Do not merge feat/res-06-prelec-devig or alter production defaults today; first run a 1-day head-to-head bake-off on the frozen Novig skewed ladder panel comparing parameter-free Power (method="log", 0.3703 ladder log-loss) against fitted Prelec (method="prelec", 0.3766 ladder log-loss) with game-clustered p-values, full ECE/tail-ECE diagnostics, and per-stat splits. Promote whichever candidate wins that bake-off (presumptively Power log) into ev/props.py strictly for LADDER_DEVIG_BOOKS = {"novig"} on skewed continuous-stat ladder rungs (pass_yds, rec_yds, receptions, rush_yds, p ≤ 0.35 or p ≥ 0.65), while keeping pass_tds, modal main-line props, and first-scorer markets on proportional until their respective data/banking gates clear and gating live operation on a 14-day rolling (book, sport, stat) tail-bias and log-loss circuit breaker.
