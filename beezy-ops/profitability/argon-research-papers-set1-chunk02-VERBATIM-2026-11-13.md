# Argon verbatim: research papers consult, set 1, chunk 02 (Ganeshapillai 2014 ruled in full; Gong 2023; Graham 2015; Graham 2020; Goldsberry 2013 irrelevant; Everett 2024 + Franks 2015 skipped as already ruled) — ran 23:38-23:42 CT, Nov 13, 2026
# Chat: https://gemini.google.com/app/278d3afea47c82ba (title: Argon Research Paper Architecture Review)
# Transcription note from the browser lane: formulas rendered as math in the UI are reproduced inline; inline source-citation chips are not part of the response prose and were omitted by the lane.

Nothing in set1-chunk-02.txt implies a concrete architecture, model, or execution change beezy should adopt (0 ADOPT, 4 REJECT, 0 NEEDS-LUC, plus 1 auditable irrelevant paper and 2 skipped papers already ruled in a prior chat). Every evaluated paper proposes either an unanchored standalone outcome/rating model, an in-game managerial decision heuristic, or a post-hoc genetic-programming filter/staking scheme without multi-book consensus log-odds offsets or probability calibration checks.

1. In-Game Pitcher-Removal Binary Classifier on Pitcher's Total Bases (PTB)

Verdict: REJECT

Papers cited: Ganeshapillai & Guttag (2014), "A Data-driven Method for In-game Decision Making in MLB" (ganeshapillai-2014-in-game-decision-making-mlb.txt, MIT Sloan 2014).

The change in one paragraph: Train a multi-task ridge regression (w_j = w_0 + v_j) to predict a starting pitcher's next-inning Pitcher's Total Bases (PTB = 0.89[1.255(H − HR) + 4HR] + 0.56[BB + HBP − IBB]) from the 5th inning onward using prior-inning pitch-zone/velocity histograms and shrunk matchup priors, then apply a pitcher-specific threshold cutoff (sign(x_i w_j^T − b_j)) to predict whether a run will be surrendered in the next inning. This is rejected because beezy is a pre-game sports-betting product rather than an in-game managerial bullpen advisor, and Ganeshapillai & Guttag's model is a standalone, non-probabilistic threshold classifier that omits betting market odds, cannot evaluate two-sided counterfactuals (1,037 innings where managers pulled starters against the model's keep recommendation have no ground truth), and ignores replacement bullpen quality. Using linear-weights run estimators instead of raw runs to strip out single-inning sequencing luck is already standard in beezy's MLB feature pipelines (statcast / xwOBA), offering no new pre-game prop or F5/GAME residual signal.

The gate or spike that proves it: No spike warranted under Doctrine 8; any MLB starter-outs or full-game residual feature must operate strictly on pre-game inputs and beat de-vigged multi-book closing consensus log-loss with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone non-probabilistic sign classifier with no de-vigged consensus log-odds offset and no ECE ≤ 0.015 calibration), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (no engineering build without a justified pre-game spike).

2. Synergy Play-Type K-Means++ Archetypes & Stint-Level Hierarchical Bayesian Plus-Minus for NBA

Verdict: REJECT

Papers cited: Gong (2023), "Estimating Positional Plus-Minus in the NBA" (gong-2023-positional-plus-minus-nba.txt, MIT Sloan 2023, Paper ID 111280).

The change in one paragraph: Cluster NBA players (≥ 10 MPG) into 7 offensive play-type archetypes (Roll and Cut Big, Post-up Big, Skilled Big, Movement Shooter, Spot-up Shooter, Versatile Scorer, Pick and Roll Attacker) via K-means++ on Synergy Sports possession shares alongside 3 official defensive position groups (Big, Forward, Guard), and fit a stint-level Gibbs-sampled hierarchical Bayesian linear regression (Y = Xβ + Zγ + e) on offensive points per 100 possessions as a lineup or rotation-replacement covariate. This touches two already-failed/killed tracks (Doctrine 5: Minutes Program on/off ridge refit failed its 10% error-reduction bar at 6.7%; Doctrine 7: standalone models killed) and adds no new evidence to resurrect either. Gong's model estimates retrospective stint-level team scoring efficiency rather than individual player minutes, 3-point attempts, or rebounds, leaves ~20% of roster players (< 10 MPG) unclustered under flat N(0, 100) priors, reports zero out-of-sample predictive validation or market-consensus anchoring, and depends on proprietary Synergy Sports play-type data.

The gate or spike that proves it: No spike warranted; any future NBA role/minutes feature must use free data, enter a market-anchored residual model (ECE ≤ 0.015), and pass same-case grading on beezy's locked Minutes frame (Doctrine 5).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone stint-level scoring rating with no consensus log-odds offset), Doctrine 3 (NBA live signal is restricted to threes and rebounds props, not team net rating), Doctrine 5 (on/off stint regressions failed pre-registered minutes bars), Doctrine 7 (standalone models killed), and Doctrine 8 ($0 new paid data sources; Synergy Sports play-type feeds barred).

3. Standalone Gamma-Pythagorean MLB Run Simulator with Daily Genetic-Programming Filters & Exponential Staking

Verdict: REJECT

Papers cited: Graham (2015), "Diamonds on the Line: Profits through Investment Gaming" (graham-2015-diamonds-on-the-line-mlb-betting.txt, MIT Sloan 2015).

The change in one paragraph: Predict MLB team runs/out via a zero-intercept linear regression on batter/pitcher hit-and-walk percentages, parameterize Gamma run distributions (α = μ²/δ², β = δ²/μ) to simulate squared Pythagorean win probabilities (Γ_RS² / (Γ_RS² + Γ_RA²)), filter bets through 10 asymmetric road/home thresholds (including an upper edge cap of < 17%–21%) re-optimized daily via genetic programming on trailing 30-day profit, and size stakes exponentially (%Bankroll = 7.9 ⋅ 0.0061 ⋅ e^{0.484 ⋅ EDGE}). This is rejected because the simulator is a standalone box-score model without a fixed de-vigged consensus log-odds offset or ECE ≤ 0.015 calibration check, and re-optimizing 10 filter cutoffs every day on a 30-day profit window is severe post-hoc curve-fitting that explains the paper's implausible 4-month 14× bankroll claim. While capping extreme model-vs-market divergences ("EDGE Upper") aligns conceptually with winner's-curse protection, beezy already enforces a pre-registered 3 to 12 pp soft-layer gate (Doctrine 4) and outcome-calibrated edge caps without unstable exponential staking.

The gate or spike that proves it: No spike warranted; any future MLB game-line work is gated behind closing-line residual validation (paired log-loss beat over consensus close, ECE ≤ 0.015, and fixed pre-registered gates).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone Gamma-Pythagorean probability rather than a market-anchored log-odds residual; zero calibration evaluation), Doctrine 7 (standalone models killed), and Doctrine 8 (daily genetic-programming re-optimization of filter boundaries directly violates the ban on post-hoc bar tuning).

4. Linear Micro/Macro MLB Probability Blend (ΔOPS Pythagorean + NegBin) & Genetic-Programming Sizing

Verdict: REJECT

Papers cited: Graham (2020), "Bettor Up: Assess, Analyze, and Achieve" (graham-2020-bettor-up-baseball-betting.txt, MIT Sloan 2020, ID 1548878).

The change in one paragraph: Combine five MLB win-probability estimates—single-book moneyline implied probability, a platoon/home-road batter-vs-pitcher ΔOPS Pythagorean formula (α = 3.374), team runs Pythagorean (α = 1.77), 120 rolling 6-month negative-binomial Monte Carlo run distributions, and a 4-variable K/BB + OPS logistic regression—via a linear convex combination (P(W)_micro + P(W)_macro = 1) optimized alongside weighted Kelly/edge/payoff rules and hard odds/rank filters (no favorites shorter than −138, competitive advantage rank < −13 road or > +15 home) using genetic programming. This is rejected because blending four unanchored box-score models with a single sportsbook's moneyline in linear probability space (further marred by a 110-denominator bug in Appendix H's NImProb function and a season-level ΔOPS correlation r = 0.933 misapplied to single-game pricing) fails beezy's fixed log-odds offset architecture and ECE ≤ 0.015 calibration standard. Moreover, fitting genetic-programming weights and hard cutoffs on historical P&L (including a tiny 2019 LCS sample) violates Doctrine 8 and ignores multi-book soft-line screening.

The gate or spike that proves it: No spike warranted under Doctrine 8; any MLB probability combination must operate in log-odds space anchored to multi-book consensus fair and pass pre-registered walk-forward log-loss and calibration gates.

Doctrine conflicts: Conflicts with Doctrine 1 (linear probability averaging with a single book's implied probability instead of a fixed de-vigged multi-book consensus log-odds offset; uncalibrated outputs), Doctrine 4 (benchmarks against single sharp books rather than soft-line discrepancies against consensus close), Doctrine 7 (standalone sub-models killed), and Doctrine 8 (genetic-programming post-hoc tuning of weights and cutoffs).

Irrelevant Papers & Auditable Coverage Footer

Irrelevant Paper in This Chunk:

goldsberry-2013-dwight-effect.txt — Goldsberry & Weiss (2013), "The Dwight Effect: A New Ensemble of Interior Defense Analytics for the NBA" (MIT Sloan 2013). Why irrelevant: Computes purely descriptive 3-zone "spatial splits" (close-range, mid-range, 3-point shot frequency and FG%) and defender proximity tables (< 1, 3, 5 feet) for 52 NBA centers using 2011–2013 STATS SportVU optical tracking coordinates. Contains zero predictive modeling, zero betting odds, and zero out-of-sample evaluation, while relying on unavailable paid optical tracking feeds (Doctrine 8) and measuring interior rim FG% outside beezy's NBA threes/rebounds prop scope (Doctrine 3).

Auditable Coverage Check (set1-chunk-02.txt — 7 of 7 papers accounted for):

everett-2024-strain-of-success-injury-risk.txt — Skipped (already ruled REJECT in prior chat).

franks-2015-counterpoints-defensive-metrics.txt — Skipped (already ruled REJECT in prior chat).

ganeshapillai-2014-in-game-decision-making-mlb.txt — Ruled in full: REJECT (Ruling 1).

goldsberry-2013-dwight-effect.txt — Judged irrelevant (listed above).

gong-2023-positional-plus-minus-nba.txt — Ruled: REJECT (Ruling 2).

graham-2015-diamonds-on-the-line-mlb-betting.txt — Ruled: REJECT (Ruling 3).

graham-2020-bettor-up-baseball-betting.txt — Ruled: REJECT (Ruling 4).
