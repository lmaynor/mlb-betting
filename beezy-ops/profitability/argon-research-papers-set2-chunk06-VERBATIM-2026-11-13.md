# Argon verbatim: research papers consult, set 2, chunk 06 (Snowberg & Wolfers; Wheatcroft 2020; Piette; Martonosi; Majumdar)
# Chat ran 22:58-23:02 CT, Nov 13, 2026. Contains the consult's only ADOPT and only NEEDS-LUC so far.

1. Favorite-Longshot Bias (Prelec / Power) De-Vigging Transform for Skewed Consensus Offsets

Verdict: ADOPT

Papers cited: Snowberg & Wolfers (2010), "Explaining the Favorite-Longshot Bias: Is it Risk-Love or Misperceptions?" (NBER Working Paper 15923).

The change in one paragraph: Replace proportional/multiplicative overround normalization in beezy's leave-one-out multi-book consensus fair calculator with a one-parameter Prelec / power-law favorite-longshot bias (FLB) inverse probability-weighting transform (π^{-1}(p), where market-implied probabilities π(p) = exp(−(−ln p)^α) with α < 1 overweight small tail probabilities and underweight high probabilities) specifically on skewed markets—alt ladders, first-scorer accumulators, and lopsided player props—while also logging the unreduced leg-product baseline (∏ π^{-1}(p_i)) for multi-leg combo diagnostics. Snowberg & Wolfers demonstrate across 6.4 million U.S. starts (plus 3.1 million Australian/U.K. bookmaker and pari-mutuel starts) that equilibrium odds embed systematic probability misperceptions (α ≈ 0.928) rather than risk-loving utility, and that bettors fail to reduce compound lotteries (evaluating multi-leg bets leg-by-leg rather than jointly, which causes extreme single-leg longshots to carry heavy overpricing while compound combinations of moderately priced legs do not incur an extra risk penalty). Expected effect: removes residual longshot overestimation and favorite underestimation from beezy's fixed consensus log-odds offset on skewed rungs and first-scorer accumulators, improving tail calibration toward the ≤ 0.015 ECE bar and preventing false-positive EV flags on overpriced longshot ladders.

The gate or spike that proves it: A < 1-day offline Python spike on already-banked closing-line captures (NBA/NHL props), live-banked alt ladders, and first-scorer accumulators comparing walk-forward out-of-sample ECE and log-loss of multiplicative de-vigging against one-parameter Prelec/power de-vigging (α fit strictly out-of-sample on prior dates); promote to v1 board consensus fair only if it achieves statistically significant paired log-loss improvement on skewed markets (p < 0.05), keeps overall and tail-decile ECE ≤ 0.015, and does not degrade soft-layer blend ROI at the 3–12 pp gate.

Doctrine conflicts: None; directly strengthens Doctrine 1 (improving calibration of the fixed consensus log-odds offset without altering the residual learner), corroborates Doctrine 4 (Snowberg & Wolfers confirm that blindly betting favorites still yields −5.5% ROI after vig, proving soft-line selection is mandatory), and requires zero new paid data under Doctrine 8.

2. Market-Implied Expectation Surprise Quantile (COD / Trailing Streak Overreaction Residual)

Verdict: NEEDS-LUC

Papers cited: Wheatcroft (2020), "Profiting from overreaction in soccer betting odds" (Journal of Quantitative Analysis in Sports 16(3): 193–209).

The change in one paragraph: Compute a trailing Combined Odds Distribution (COD) surprise quantile (ϕ_{N,r}, derived via 512 Monte Carlo draws of a team's historical de-vigged match probabilities over the prior r games) as a market-anchored residual feature capturing bookmaker/bettor overreaction to recent streaks ("hot hand fallacy"), initially tested on live-banked NCAAF game lines and, only if Luc authorizes reopening soccer, on European soccer 1X2/totals. Standing kill notice (Doctrine 7): Standalone soccer Dixon-Coles (c = 0) and standalone models were killed and must not be quietly resurrected; the precise new evidence Wheatcroft (2020) adds is a market-anchored odds-residual feature (not a standalone Poisson goal model) that improves logistic win-prediction AIC by 44.5 (home) and 28.8 (away) (p < 0.001 on both home and away COD terms) across 136,011 matches in 20 European leagues (2005–2018) and isolates positive soft-book ROI in the lowest 2–3 COD deciles. Expected effect: captures systematic market overreaction to short-term variance on teams underperforming their pre-game closing expectations without introducing non-market priors.

The gate or spike that proves it: Requires Luc's explicit scope approval before touching soccer (Doctrine 7 & Doctrine 8 reallocation rule); if approved for NCAAF game lines or a gated soccer test, run a < 1-day walk-forward spike entering logit(p_mkt) as a fixed offset (not a free regressor) alongside COD_home and COD_away, requiring out-of-sample log-loss improvement over the consensus close (p < 0.05), ECE ≤ 0.015, and positive soft-layer blend ROI at a pre-registered 3–12 pp gate.

Doctrine conflicts: Touches Doctrine 7 (killed soccer track—requires Luc's explicit go-ahead to reopen), conflicts with Doctrine 1 as written in the paper (Wheatcroft estimates a free intercept and linear slope on implied probability rather than fixing logit(p_mkt) as an offset and reports no ECE check), and requires stricter separation of closing-line beat vs. soft-book lag under Doctrine 4 (Wheatcroft evaluates raw football-data.co.uk max odds).

3. Career-Constant Bayesian Point-Mass Mixture Random Effects for MLB Pitching Metrics

Verdict: REJECT

Papers cited: Piette, Braunstein, McShane, & Jensen (2010), "A Point-Mass Mixture Random Effects Model for Pitching Metrics" (Journal of Quantitative Analysis in Sports 6(3), Article 8).

The change in one paragraph: Fit a hierarchical Bayesian spike-and-slab random-effects model (α_i ∼ (1 − p_1)δ_0 + p_1 N(0, τ^2), variance-weighted by innings pitched) across 20 MLB pitching statistics to estimate pitcher-specific baseline rates for MLB props or game lines. This is rejected because Piette et al. model career-constant player means over 1974–2008 without betting market odds offsets, park factors (the authors explicitly note Coors/GABP/Citizens Bank inflate worst-5 HR/9 estimates), opponent adjustments, within-season form decay, or out-of-sample predictive validation. One zero-cost feature-hygiene guardrail from the paper is worth retaining passively in feature engineering: compound ratio features (K/BB, GB/FB) exhibit near-pure noise (p̂_1 = 0.317 and 0.442) compared to their constituent rates (K/9, BB/9, GB%, FB%, p̂_1 = 0.877–0.984) and fool standard shrinkage estimators, so beezy's hierarchical and residual models should always use component rates rather than ratios.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future MLB hierarchical feature must enter a market-anchored residual model with a fixed multi-book consensus log-odds offset and clear ECE ≤ 0.015 plus out-of-sample log-loss gain.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone player talent parameter μ + α_i with no market consensus offset and no calibration evaluation) and Doctrine 7 (standalone non-market-anchored models killed).

4. All-or-Nothing 7-Classifier Unanimous Voting & Order-Statistic Lineup PMM Classification

Verdict: REJECT

Papers cited: Martonosi, Gonzalez, & Oshiro (2023), "Predicting Elite NBA Lineups Using Individual Player Order Statistics" (arXiv:2303.04963v1).

The change in one paragraph: Sort the 5 on-court NBA players' per-minute box and hustle statistics into order statistics (X_(1) ≤ ⋯ ≤ X_(5)) and pass them through a 7-classifier unanimous-consent voting gate (All-or-Nothing Classifier, numVotes = 7) to classify positive lineup net rating (PMM > 0) or filter NBA props/lineup strength. This is rejected because the ANC outputs an uncalibrated binary vote (52.3% overall accuracy, ~13.7% recall, predicting zero elite lineups for 14 of 30 NBA teams) with no market consensus offset, collapses completely under coaching/scheme changes (0/47 elite lineups predicted for 2018–19 Milwaukee) or rookie/low-minute rotations (0/36 for the LA Clippers), and relies primarily on trailing individual PMM(1)—touching beezy's already-failed on/off Minutes track without solving pre-game minutes allocation.

The gate or spike that proves it: No spike warranted; any future use of free box-score teammate order statistics (e.g., sorted active-roster rebounding or 3-point rates) would have to beat beezy's locked NBA threes/rebounds residual model on held-out log-loss with ECE ≤ 0.015 in a < 1-day test.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone non-market-anchored binary classifier failing ECE ≤ 0.015), Doctrine 5 (relies on trailing on/off plus-minus indicators without passing same-case minutes grading on a locked rebuilt frame), and Doctrine 7 (standalone models killed).

5. Multi-Season Club Telemetry (GPS / Skinfold / Questionnaire) & SMOTE ANN/XGBoost Injury Classification

Verdict: REJECT

Papers cited: Majumdar, Bakirov, Hodges, McCullagh, & Rees (2024), "A multi-season machine learning approach to examine the training load and injury relationship in professional soccer" (Journal of Sports Analytics 10: 47–65).

The change in one paragraph: Train SMOTE-oversampled, cost-weighted (1:9 / 1:11) XGBoost and neural network classifiers on daily GPS accelerometer loads, fortnightly caliper skinfolds, daily player RPE/sleep/soreness questionnaires, and rolling ACWR/MSWR/EWMA workload ratios to predict 7-day non-contact injury risk for availability or soccer modeling. This is rejected because 100% of its core inputs are proprietary club-internal sports-science telemetry unavailable to beezy, its predictions are uncalibrated with 10%–13% precision (87%–90% false-alarm rate, which would destroy board coverage if used as an availability gate), its top training SHAP feature (EWMA Meta Energy > 6.14) had zero triggers in the test half-season, and the authors confirm models fail to generalize even across different soccer clubs.

The gate or spike that proves it: No spike warranted under Doctrine 8 ($0 new paid/private data sources) and Doctrine 7 (soccer killed).

Doctrine conflicts: Conflicts with Doctrine 8 (requires private club wearable/medical telemetry), Doctrine 1 & Doctrine 5 (uncalibrated SMOTE probabilities with 87%–90% false-positive rate and unconditioned ACWR ratios), and Doctrine 7 (killed soccer track).

Irrelevant Papers (Auditable Coverage of set2-chunk-06.txt)

majumdar-2024-multi-season-machine-learning-approach.txt (Majumdar et al., 2024): Ruled REJECT in Ruling 5 above for completeness, and judged operationally irrelevant to beezy because it is an internal club sports-science load-management study built on private AFC Bournemouth GPS wearables, skinfold calipers, and daily player wellness questionnaires with zero odds, market lines, or public data equivalents. (All 5 papers in set2-chunk-06.txt—Majumdar et al. 2024, Martonosi et al. 2023, Piette et al. 2010, Snowberg & Wolfers 2010, and Wheatcroft 2020—are accounted for above.)
