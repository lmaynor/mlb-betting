# RUL-20261201 — Prop model wiring, calibration program & Kalshi sequencing

Reviewer: Gemini 4 Argon, thinking High, Google AI Studio. Single submission, run 2026-12-01 21:19–21:23Z. Response saved verbatim below before any summary was written.

---

ARCHITECTURE & GATE-DIRECTION RULING: PROP MODEL WIRING, CALIBRATION PROGRAM & KALSHI SEQUENCING

Q1. Panel-First State vs. Immediate Model Wiring on Kalshi

VERDICT

Panel-first on Kalshi is currently RIGHT and mandatory for capital protection across every family except NHL Goals (which should be wired into Kalshi shadow immediately after the Dec 2–4 NBA build).

Here is why that is the state and why it is right: across 40,532 graded board rows (Nov 2–24), our raw fundamental probability beats the de-vigged market fair in ZERO families. Our served sportsbook board ties the market (0.6846 vs 0.6846 NBA pooled log loss) only because our serving blend weights are tiny and the market carries the load. When a bottom-up model has a calibration slope of -0.07 (NBA points) or 0.31 (NBA rebounds), its deviations from market consensus are noise or overconfident dispersion. If you drop the consensus floor (POWER-devig panel fair > ask + exact fee) and wire uncalibrated raw probabilities into automated Kalshi taking, the engine will systematically buy its own specification errors whenever a Kalshi market sits near true fair value.

The single exception ready for immediate Kalshi wiring is NHL Goals. It is the only Kalshi-listed prop family with a dedicated fitted model (XGBoost + NegBin), an AS GOOD calibration grade, and proven walk-forward blend uplift (c = +0.37 across 5,763 priced / 5,453 graded rows). Furthermore, the Nov 30 canary proved that panel-only pricing fails structurally on Kalshi NHL goals because sportsbook two-way panels cover only a minority of the ~195 listed markets per game, producing zero candidates.

FAMILY PRIORITY ORDER & DAY-1 GATING MATRIX

Priority | Family | Evidence Grade & Status | Day-1 Kalshi Blend Weight (w_model / w_panel) | Consensus Floor (panel_fair > ask + exact_fee) | EV Floor on Blend | Day-1 Execution Mode
1 | NBA Rebounds | Slope 0.31 (WORSE); standalone fundamental -4.92% EV in replay. Admitted via Track B (STACK+E) microstructure exception. | 0.00 / 1.00 (100% panel-anchored STACK+E) | RETAINED (Hard floor) | RETAINED (>= +2.5c) | LIVE (Evaluated at Dec 13 decision read).
2 | NHL Goals | AS GOOD slope; dedicated XGBoost + NegBin; walk-forward c = +0.37 (5,453 graded rows). | Matched rows: 0.35 / 0.65; Unmatched rows (no panel): 1.00 / 0.00 | Matched: RETAINED on Day 1 (test Soft Floor -1.5c in parallel shadow); Unmatched: Dropped in Shadow Only | Matched: RETAINED (>= +2.5c); Unmatched Shadow: Raised to >= +3.5c | SHADOW NOW (Dec 5–6) to earn Track A (7 verified shadow slates, mean CLV >= +1.5c) by Dec 15.
3 | NHL Saves | Forward paper n=305: AS GOOD slope +0.90, log loss 0.6955 vs 0.6922 market, but -7.1pp level bias (44.7% priced vs 51.8% realized overs). | 0.20 / 0.80 (Post-Dec 21 only, after -7.1pp intercept fix) | RETAINED | RETAINED (>= +2.5c) | FROZEN in Paper Track until Dec 21 per prior ruling.
4 | NBA Assists & NBA Threes | Slopes 0.45 (Assists) and 0.50 (Threes) — real directional signal, ~2x overconfident spread. | 0.00 / 1.00 until post-Dec 15 shrinkage refit (then 0.15–0.25 / 0.75–0.85 in shadow) | RETAINED | RETAINED (>= +2.5c) | BLOCKED from fundamental voice until Dec 16+ Props Phase 2. Panel-only shadow allowed for Track B testing.
5 | NBA Steals, Blocks & NHL Blocked Shots | Slopes 1.07 (Steals), borderline (Blocks), thin (NHL BS), but NO dedicated model (0.00 blend voice; shared hierarchical engine). | 0.00 / 1.00 | RETAINED | RETAINED (>= +2.5c) | HOLD. "AS GOOD" slope is a flat-prior artifact, not standalone edge. Do not wire.
6 | NBA Points & NBA Combos | Slopes -0.07 (Points, variation is noise) and ~0/negative (Combos). | 0.00 / 1.00 (Hard ban on model probability) | RETAINED | RETAINED (>= +2.5c) | BANNED from fundamental pricing until structural rebuild post-Dec 15.
— | NHL SOG & NHL Assists | SOG: Verified (0.6806 vs 0.6823 on 16,267 lines, +5.1% ROI at 3-12pt gate, slope 0.55). Assists: Owner-excluded. | N/A on Kalshi (Board-only for SOG at ~0.33 weight) | N/A | N/A | DEAD ON KALSHI. Kalshi lists no SOG series; NHL Assists is permanently excluded.

Q2. The Model Improvement Program & Promotion Gate Ladder

1. DIAGNOSIS & FIXES FOR THE FOUR FAILURE MODES IN EVIDENCE ITEM 1

Per the Nov 30 ruling, all prop modeling on unproven families remains stopped until after the Dec 15 live-prop liquidity gate. When the Dec 16+ Props Phase 2 window opens, work executes in the exact sequence below, targeting the specific mathematical failures measured on Nov 24:

Sequence 1 (Dec 16–20): Fix Overconfident Dispersion (0.30 <= Slope <= 0.60)

Affected Families: NBA Threes (0.50), NBA Assists (0.45), NBA Rebounds (0.31), and NHL SOG (0.55, board-only).

Failure Mechanism: These models contain real fundamental signal (positive slope), but their probability spreads away from baseline are 2x to 3x too aggressive. In bottom-up rate × minutes models, multiplying point forecasts (M̂ × R̂) or using standard Poisson tails fails to propagate minutes uncertainty and game-script variance. Tail strike probabilities come out too far from 0.50, tanking raw log loss.

Technical Fix:

Compound Variance Propagation: Explicitly propagate minutes variance into the count distribution: Var(Y) = E[M]Var(R) + E[R]^2 Var(M). Replace Poisson layers with Overdispersed Negative Binomial (or Zero-Inflated NegBin for Threes) where dispersion α_i widens as projected rotation stability drops.

Out-of-Fold Log-Odds Shrinkage (Temperature Scaling): Fit an out-of-fold shrinkage scalar γ ∈ (0, 1) on raw model log-odds relative to an empirical-Bayes positional/minute prior (keeping market odds strictly as benchmark/witness, never a feature). Compressing log-odds by ~0.45–0.55 directly lifts calibration slope toward 1.00.

Sequence 2 (Dec 21 Promotion Window): Fix Level Bias with Intact Slope (Slope ~ 0.90, Bias -7.1pp)

Affected Family: NHL Saves (forward paper n=305, slope +0.90, log loss 0.6955 vs 0.6922 market, priced overs 44.7% vs realized 51.8%).

Failure Mechanism: Cross-sectional goalie/matchup differentiation is strong (+0.90 slope), but the unconditional mean save projection is shifted too low by ~1.5 to 2.0 saves per game (regime drift between historical training shot-volume/pull-rate priors and November 2026 league pace).

Technical Fix: Apply a rolling 30-day Empirical-Bayes league-environment intercept offset to the expected shots-against/save-rate baseline (or a single recalibrated log-odds intercept β_0 fitted on pre-window walk-forward residuals) while locking the relative feature weights that produced the +0.90 slope.

Sequence 3 (Dec 22+ / January): Structural Rebuild of Noise/Mean-Specification Failures (Slope <= 0.00)

Affected Families: NBA Points (-0.07) and NBA Combos (~0/negative).

Failure Mechanism: Shrinkage cannot fix a -0.07 slope. NBA Points is a high-variance compound outcome (Minutes x Usage x 2P% x 3P% x FTR). Books rapidly price lineup news, injury usage redistribution, and game total/spread context, whereas rolling player averages lag role shifts. NBA Combos fail because summing independent P+R+A distributions ignores strong positive covariance driven by shared minutes and pace.

Technical Fix:

Condition on Dec 2–4 NBA Game Engine Outputs: Feed the game engine's projected pace, implied team total, and 4th-quarter blowout probability directly into the player minutes and shot-attempt priors.

Active-Lineup Usage Reallocation: Build an explicit on/off teammate injury redistribution matrix (reallocating missing usage and shot share among confirmed active starters).

Kill Independent Combo Addition: Price Combos via joint Monte Carlo draws sharing a common latent Minutes and Game Pace draw across Points, Rebounds, and Assists.

2. MEASURED PROMOTION BARS: THE 3-TIER KALSHI GATING LADDER

Every prop family on Kalshi is governed by this three-tier promotion ladder. No family skips a tier.

TIER 1: Panel-Gated (Track B Microstructure Exception)

Entry / Retention Bar:

Raw model fails Tier 2 bars (slope < 0.80 or zero walk-forward blend uplift), AND

Family passes Track B: 10 slates, >= 50 clusters, mean net CLV >= +2.0c, bootstrap lower bound > 0 (currently ratified for NBA Rebounds STACK+E).

Kalshi Gating Rules:

w_model = 0.00 (100% POWER-devig / Book-Trust panel fair).

Consensus Floor: MANDATORY (panel_fair > ask + exact_fee).

EV Floor: MANDATORY (>= +2.5c).

Coverage: Trades only on panel-matched rows. Unmatched Kalshi markets are hard-blocked.

TIER 2: Probability-Weighted (Track A Fundamental Blend)

Measured Promotion Bars (Walk-Forward OOS + Kalshi Shadow):

Walk-Forward OOS Sample: n >= 2,000 graded lines against box-score masters.

Calibration Bar: Post-calibration slope in [0.80, 1.15] AND absolute level bias <= 1.5pp (|mean(p_model) - mean(y)| <= 0.015).

Walk-Forward Blend Uplift: There exists a model weight w_model in [0.15, 0.40] such that LogLoss(p_blend) < LogLoss(p_panel) out-of-sample with bootstrap 95% confidence lower bound > 0 (currently met by NHL Goals at c = +0.37 on 5,453 rows).

Track A Forward Gate: 7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c.

Kalshi Gating Rules:

Blend Weight: w_model in [0.15, 0.35], w_panel in [0.65, 0.85] (sized via quarter Kelly on the heavily market-blended probability before log-growth math).

EV Floor: RETAINED (>= +2.5c on the blend).

Consensus Floor Relaxation (Soft Consensus Floor): On matched rows, once Track A (7 slates, CLV >= +1.5c) is ratified, the hard consensus floor (panel_fair > ask + exact_fee) may relax to a Soft Consensus Floor: allow taking up to 1.5c through the panel fair (panel_fair >= ask + exact_fee - 1.5c) IF AND ONLY IF blended_fair >= ask + exact_fee + 2.5c AND model-panel divergence is within the trusted regime (3pp <= |p_model - p_panel| <= 12pp, mirroring the verified SOG 3–12pt soft-gate discipline).

TIER 3: Probability-Only (Autonomous Pricing / Consensus Floor Dropped)

Measured Promotion Bars (Earned per family + strike bucket):

Must already pass all Tier 2 (Track A) bars.

Standalone Parity Bar: Across n >= 3,000 graded rows, standalone calibrated model probability achieves LogLoss(p_model) <= LogLoss(p_panel) (or within +0.0010 noise tolerance), with calibration slope in [0.90, 1.10] and level bias <= 1.0pp checked independently across main lines (0.5) and alt/tail strikes (1.5+, 2.5+).

Unmatched / Panel-Blind Forward Shadow Bar: Across 14 verified shadow slates (>= 200 unmatched Kalshi markets) priced without a sportsbook panel, standalone model probability achieves positive Brier Skill Score (BSS > 0) vs. Kalshi entry mid, calibration slope [0.85, 1.15], and simulated net edge after exact fees > 0 at the 95% bootstrap lower bound.

Kalshi Gating Rules:

Consensus Floor: DROPPED on unmatched Kalshi markets (allowing the engine to trade the majority of the ~195 Kalshi player-prop markets per game where sportsbooks post no two-way panel).

Safety Haircuts: Prior-blend p_model with 0.25 weight on an empirical-Bayes positional/TOI prior (or Kalshi mid with winner's-curse haircut), raise the EV Floor to >= +3.5c over ask + exact_fee, and cap stake sizing at 1/8th Kelly (half of standard quarter-Kelly) to price in solo-model exposure.

Q3. NHL Goals: Fastest Honest Path to a Model-Priced Kalshi Shadow

VERDICT

No refit precedes the shadow. The shadow itself is the measurement.

Why:

NHL Goals already passed walk-forward verification: It has a dedicated fitted XGBoost + NegBin model in the live serving bundle, graded AS GOOD on Nov 24, with walk-forward blend evidence c = +0.37 across 5,763 priced / 5,453 graded rows.

Respects the Dec 15 Modeling Freeze: Under the Nov 30 ruling, prop model refits are frozen until after the Dec 15 liquidity gate. Wiring an already-fitted serving bundle into the Kalshi shadow evaluator is plumbing/measurement, not new modeling—and wiring it on Dec 5–6 gives us the exact 9-day window needed to bank the 7 verified shadow slates (mean CLV >= +1.5c) required for Track A admission at the Dec 15 gate.

WIRING, STRIKE PAIRING & COVERAGE ARCHITECTURE (EXECUTE DEC 5–6)

Direct Serving-Bundle Wiring:

Point the Kalshi NHL evaluator at the existing sportsbook prop board serving bundle (XGBoost + NegBin).

For every active NHL player i in game g, extract the fitted Negative Binomial parameters (μ_i,g, α_i,g) (or the discrete goal PMF vector P(G_i,g = k) for k ∈ {0, 1, 2, 3, 4+}) rather than just a single 0.5 line probability.

Join to Kalshi market tickers via the verification layer's canonical (game_id, player_id) entity map.

Exact Strike Pairing Across All Kalshi Goal Thresholds:

Kalshi lists player goal markets across multiple discrete thresholds per player (1+ Goals = strike 0.5; 2+ Goals = strike 1.5; 3+ Goals = strike 2.5).

Compute exact model survival probabilities per strike K ∈ {0.5, 1.5, 2.5} directly from the Negative Binomial PMF:

p_model(G_i,g > K) = 1 − Σ_{y=0}^{⌊K⌋} NegBin(y | μ_i,g, α_i,g)

Join p_model(player_id, strike = K) to p_panel(player_id, strike = K) at the identical strike K. Never cross-pair an Anytime Goalscorer (0.5) book panel with a 1.5 or 2.5 Kalshi contract.

One-Way Book Handling: Many sportsbooks quote Anytime Goalscorer (0.5) or 2+ Goals (1.5) as one-way "Yes" odds or wide-hold two-way markets. Require a valid two-way sharp/multi-book quote to form p_panel(K) via POWER-devig; if only one-way high-vig book odds exist at strike K, classify that strike as Panel-Unmatched.

Two-Cohort Coverage Handling (Solving the ~195 Markets/Game Bottleneck):
Instead of dropping the majority of the ~195 Kalshi markets per game where no two-way book panel exists (which caused the Nov 30 canary to produce zero candidates), partition every Kalshi NHL goal market into two distinct shadow cohorts:

Cohort A — Panel-Matched Strikes (Track A Live Candidate):

Condition: Valid two-way POWER-devig panel exists at (player_id, strike = K).

Pricing: p_blend = 0.35 * p_model(K) + 0.65 * p_panel(K) (aligned with c = +0.37 walk-forward evidence).

Shadow Gating: Log candidates passing (a) Hard Consensus Floor (p_panel > ask + exact_fee AND p_blend >= ask + exact_fee + 2.5c) and (b) Soft Consensus Floor (p_panel >= ask + exact_fee - 1.5c AND p_blend >= ask + exact_fee + 2.5c with |p_model - p_panel| <= 10pp).

Promotion Target: 7 verified shadow slates with mean CLV >= +1.5c by Dec 15 → promotes to live quarter-Kelly taking on Dec 16.

Cohort B — Panel-Unmatched Strikes (Tier 3 Standalone Discovery Track):

Condition: Kalshi lists (player_id, strike = K) (depth forwards, defensemen, or 1.5 / 2.5 alt strikes), but no valid two-way sportsbook panel exists.

Pricing: p_eval = p_model(K) (requiring confirmed active roster/lineup status).

Shadow Gating: Drop consensus floor in shadow; require p_model(K) >= ask + exact_fee + 3.5c.

Measurement Target: Grade all Cohort B markets against Kalshi close (CLV) and box-score outcomes (calibration slope, level bias, and Brier Skill Score vs. Kalshi mid). If Cohort B meets the Tier 3 bars (14 slates, >= 200 markets, slope [0.90, 1.10], BSS > 0), it unlocks autonomous taking on the unmatched Kalshi tail.

Q4. Reconciliation with the Nov 27 Build Order & Master Calendar

VERDICT

The Nov 27 two-part microstructure architecture ((1) Book-Trust/Fair-Value Model + (2) Winner's-Curse Haircut Model) STANDS as our highest-leverage Kalshi pricing upgrade, but its target family list is AMENDED and its execution is RE-SEQUENCED around Q1–Q3.

1. WHAT THE NEW FACTS DO TO THE NOV 27 TARGET LIST

On Nov 27, the first build was scoped to cover NHL SOG, NHL Assists, NBA Rebounds, and NBA Points (with NHL Saves untouched until Dec 21). That list is amended as follows:

NHL Assists → PURGED: Permanently excluded by the owner. Zero engineering or modeling cycles.

NHL SOG → REMOVED FROM KALSHI BUILD: Kalshi lists no shots-on-goal series. Building a Kalshi book-trust and winner's-curse haircut layer for SOG generates zero Kalshi execution revenue. SOG remains untouched on the sportsbook subscription board (running its verified 0.6806 log-loss model at the 3–12pt soft gate).

NHL Goals → INSERTED AS PRIORITY #2 KALSHI FAMILY: Replaces NHL SOG/Assists in the Nov 27 build. Even with a 0.35 fundamental model weight on Cohort A matched rows, 0.65 of the blend comes from the sportsbook panel—and goalscorer props have wide, asymmetric book holds where weighting sharp books over soft books and applying a winner's-curse haircut directly protects our +2.5c EV floor.

NBA Rebounds & NBA Points → RETAINED IN THE BOOK-TRUST / HAIRCUT BUILD:

NBA Rebounds (STACK+E) is live and 100% panel-anchored; it needs the Book-Trust and Winner's-Curse Haircut layer immediately ahead of its Dec 13 decision read.

NBA Points has a broken fundamental model (-0.07 slope), which means its only viable path onto Kalshi prior to a January fundamental rebuild is as a Track B (100% panel-anchored microstructure) candidate tested through the Book-Trust + Winner's-Curse pipeline.

2. MASTER CALENDAR & SEQUENCING (DEC 2 – DEC 22+)

Dates | Window / Gate Milestone | Exact Deliverables & Gate Actions
Dec 2 – Dec 4 | NBA Game Engine Build (Committed Window) | 100% focus on NBA Game Engine. Zero prop work. Ensure the engine outputs game pace, implied team totals, blowout/spread probabilities, and team minute priors as clean downstream tables for Phase 2 props.
Dec 5 – Dec 6 | NHL Goals Kalshi Shadow Wiring (Q3 Fast Path) | Wire existing NHL Goals (XGBoost + NegBin) serving bundle into the Kalshi shadow pricer. Deploy exact NegBin strike pairing (0.5, 1.5, 2.5) and split logging into Cohort A (0.35/0.65 blend) and Cohort B (unmatched standalone shadow). Start the 7-slate Track A clock.
Dec 7 – Dec 12 | Amended Nov 27 Build (Book-Trust + Winner's-Curse Haircut) | Build (1) Book-Trust/Fair-Value Model (weighting sharp books over softs) and (2) Winner's-Curse Haircut Model (by book, market, and staleness), deployed onto NBA Rebounds, NHL Goals (Cohort A panel anchor), and NBA Points/Assists (Track B shadow). NHL Saves stays untouched.
Dec 13 | NBA Rebounds Decision Read | Grade live/shadow NBA Rebounds (STACK+E) against Track B bars (10 slates, >= 50 clusters, mean net CLV >= +2.0c, bootstrap lower bound > 0) with the Book-Trust/Haircut upgrade applied. Ratify scale-up or kill.
Dec 14 | Hurdle Month 1 Opens | Live Kalshi capital restricted strictly to ratified gates (NBA Game Engine lanes + NBA Rebounds if ratified Dec 13).
Dec 15 | Live-Prop Liquidity Gate & NHL Goals Track A Read | 1. Evaluate Kalshi prop orderbook depth/fill rates. 2. Grade NHL Goals Cohort A against Track A (7 verified shadow slates, mean CLV >= +1.5c). If passed, authorize live quarter-Kelly taking for Dec 16. 3. Review Cohort B progress toward the 14-slate Tier 3 bar.
Dec 16 – Dec 20 | Props Phase 2 Window Opens (Post-Liquidity Gate) | 1. NHL Goals Cohort A goes LIVE on Kalshi (if Track A passed Dec 15) at w_model = 0.35, EV floor >= +2.5c, Soft Consensus Floor (-1.5c). 2. Lift prop modeling freeze: execute Q2 Sequence 1 (compound minutes variance + overdispersed NegBin + log-odds shrinkage) on NBA Threes (0.50), NBA Assists (0.45), and NBA Rebounds (0.31) to earn Tier 2 ([0.80, 1.15] slope) shadow admission.
Dec 21 | NHL Saves Promotion Decision | Unfreeze NHL Saves (n=305+, slope +0.90, log loss 0.6955 vs 0.6922). Apply the -7.1pp level-bias intercept correction, verify OOS log loss <= market and level bias <= 1.5pp, and wire into Kalshi shadow at w_model = 0.20 with the Book-Trust panel anchor to begin its 7-slate Track A run.
Dec 22+ | NBA Points & Combos Rebuild | Execute Q2 Sequence 3: rebuild NBA Points (-0.07) conditioned on Dec 2–4 NBA Game Engine outputs and active-roster usage reallocation; rebuild NBA Combos via joint correlated simulation.
