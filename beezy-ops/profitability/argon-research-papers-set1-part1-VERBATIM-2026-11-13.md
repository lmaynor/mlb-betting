# Argon verbatim: research papers consult, set 1 (Sloan + Rosenbaum), chat 1
# Chat: https://gemini.google.com/app/34e38e30932bc61c — ran 22:53-23:01 CT, Nov 13, 2026
# COVERAGE NOTE (parent): Gemini truncated the single-file attachment; Argon saw 10 papers (Alcorn through Ganeshapillai, the last truncated at page 2) of 46 and said so. The rest were re-dispatched in chunked chats (set1 chunks 02-07; chunk 01's papers were the ones judged here).

Nothing in the attached Sloan archive implies a concrete architecture or model change beezy should adopt (0 ADOPT, 7 REJECT, 0 NEEDS-LUC, plus 3 auditable irrelevant or truncated papers). Every paper in the delivered file builds either a standalone, non-market-anchored rating/outcome model or an on-field managerial optimization tool—with zero betting-market odds offsets, zero calibration checks (ECE <= 0.015), and in most cases a hard dependency on paid optical tracking or proprietary graded data. For auditability: sloan-papers-ALL.txt contains 10 papers and truncates mid-paragraph on page 2 of ganeshapillai-2014-in-game-decision-making-mlb.txt; Rosenbaum (2004) and any Sloan papers alphabetically after Ganeshapillai were not included in the attachment.

1. Neural (batter|pitcher)2vec Matchup Embeddings as Residual Features for MLB Props

Verdict: REJECT

Papers cited: Alcorn (2018), "(batter|pitcher)2vec: Statistic-Free Talent Modeling With Neural Player Embeddings" (MIT Sloan 2018).

The change in one paragraph: Train a two-tower neural embedding network (word2vec-style 9-dimensional player vectors learned from 49-class Retrosheet play-by-play plate-appearance outcomes) and feed batter-pitcher embedding dot products or distances as residual features into beezy's MLB prop models (K, HR, BATTER_HITS, BATTER_TB). This is rejected because Alcorn's architecture is a standalone categorical outcome model without a market consensus offset, trained on static multi-year player IDs (requiring 3 seasons of plate appearances and dropping the bottom 10% of at-bats). On 2016 unseen matchups (21,479 pairs, 51,580 at-bats), it achieves only a 0.94% cross-entropy improvement over a naive player-marginal smoothing prior (2.7848 vs. 2.8113) while ignoring pitch-arsenal physics, handedness-platoon splits, park factors, and current-season form already priced into MLB closing consensus lines.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future MLB matchup embedding would have to beat beezy's locked market-anchored residual model (ECE <= 0.015) on held-out walk-forward log-loss against de-vigged consensus lines.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone softmax with no market consensus log-odds offset), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (no engineering build without a justified spike).

2. Within-Game or Rolling "Complex Heat" (Shot-Difficulty-Adjusted Streakiness) Features for NBA Threes

Verdict: REJECT

Papers cited: Bocskocsky, Ezekowitz & Stein (2014), "The Hot Hand: A New Approach to an Old 'Fallacy'" (MIT Sloan 2014).

The change in one paragraph: Compute Complex Heat (Actual FG% - Expected FG% over trailing attempts or games, controlling for shot distance, defender distance/angle, and matchup height differential) as a momentum feature for beezy's live NBA threes prop model. This is rejected on three grounds: first, computing expected shot difficulty P̂_is requires 25Hz optical player-and-ball tracking (defender proximity and angle) that beezy neither banks nor can purchase; second, the paper measures within-game 4-shot serial correlation (+0.54 pp make probability per extra prior make, leaving regression R² unchanged at 0.149), which has no validated carryover to pre-game prop markets; and third, the authors prove that "hot" shooters immediately self-select into tougher, more closely guarded shots (+2.14 ft distance, -1.0 pp expected make probability per prior make), meaning behavioral shot-selection endogeneity cancels out raw box-score make-rate lift.

The gate or spike that proves it: No spike warranted under Doctrine 8; any NBA threes feature must use free data and clear held-out walk-forward log-loss gain over the de-vigged consensus offset with ECE <= 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (uncalibrated standalone shot-make regression), Doctrine 3 (NBA signal is pre-game threes/rebounds, not in-play shot sequences), and Doctrine 8 ($0 new paid data sources; optical tracking excluded).

3. Acute:Chronic Workload Ratios (ACWR = L7 / L28) for Player Minutes, Fatigue, and Availability

Verdict: REJECT

Papers cited: Bornn, Ward & Norman (2019), "Training Schedule Confounds the Relationship between Acute:Chronic Workload Ratio and Injury: A Causal Analysis in Professional Soccer and American Football" (MIT Sloan 2019).

The change in one paragraph: Engineer trailing 7-day-to-28-day workload ratios (ACWR = L7 / L28 on minutes, snaps, or time-on-ice) as injury-risk, rest, or minutes-downside features in beezy's NBA/NFL/NHL minutes and availability pipelines. This is rejected because Bornn et al. prove via 1,000-season Monte Carlo simulation under a strict null model (where injury risk depends solely on current-session load and zero prior history) that ACWR flags outside (0.8, 1.3) generate massive false-positive correlations with injury (p = 2.6e-12, +6.8% apparent risk in Serie A; p = 1.4e-7, +10.5% in NFL) entirely due to calendar/schedule congestion confounding. Once current-session workload is conditioned on (via logistic regression or Cox survival analysis), the ACWR signal vanishes completely (p = 0.33 and p = 0.70), and beezy also lacks the team-internal inertial sensor loads on which the paper relies.

The gate or spike that proves it: No spike warranted; any future NBA minutes candidate must avoid unconditioned L7/L28 ratios and pass same-case grading on beezy's locked rebuilt frame (beating the 10% error-reduction bar that Arm S failed).

Doctrine conflicts: Conflicts with Doctrine 5 (minutes modeling requires locked same-case grading and already saw two on/off and prose attempts fail) and Doctrine 8 (no paid sensor/tracking feeds).

4. Parametric Weather-Interaction Field Goal Models (STUD / Command+) for NFL Kicking Props

Verdict: REJECT

Papers cited: Clark, Johnson & Stimpson (2013), "Going for Three: Predicting the Likelihood of Field Goal Success with Logistic Regression" (MIT Sloan 2013); Dube et al. (2025), "Doinkalytics: A New Paradigm in National Football League (NFL) Placekicking Evaluation" (MIT Sloan 2025).

The change in one paragraph: Build an NFL placekicking prop model (kicking_pts / fg_made) combining Dube et al.'s parametric weather-interaction logistic regression (STUD, using free open-meteo.com wind × temperature × distance and surface × freezing × precipitation interactions) and Clark et al.'s stadium altitude/surface adjustments, or manual upright-crossing accuracy charting (Command+). This is rejected because Command+ requires manual video charting of goalpost crossing coordinates (unautomatable), neither paper tests against sportsbook odds (which already price stadium altitude, turf, and forecast wind/cold), and beezy's NFL hierarchical stats are currently gated out of live serving pending the Nov 24 holdout after 0 of 45 NFL paper plans cleared Novig's EV gate. Two secondary findings are worth noting for future reference without code changes: Clark et al. confirm situational pressure and "icing the kicker" have zero statistical effect (p = 0.539 and 0.118), and Dube et al. show simple parametric interactions preserve distance monotonicity better than GBDTs (R^2 = 0.720 vs. 0.673).

The gate or spike that proves it: No spike warranted before the Nov 24 NFL holdout review; any post-Nov 24 kicking prop test would require open-meteo.com features to add statistically significant log-loss gain on top of the de-vigged consensus log-odds offset (ECE <= 0.015) and clear Novig EV gates.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone make-probability model with no consensus offset), Doctrine 3 (NFL hierarchical stats gated out pending Nov 24), Doctrine 6 (0/45 NFL paper plans cleared Novig EV gate), Doctrine 7 (standalone models killed), and Doctrine 8 (no manual charting or scope expansion without a spike).

5. PFF-Grade-Adjusted Massey Ratings and Player WAR (PFF WAR) for NFL Priors

Verdict: REJECT

Papers cited: Eager & Chahrouri (2020), "PFF WAR: Modeling Player Value in American Football" (MIT Sloan 2020).

The change in one paragraph: Incorporate Pro Football Focus (PFF) play-by-play facet grades (-2 to +2 across passing, rushing, receiving, blocking, coverage, and pass rush) into a Massey matrix and Random Forest facet-importance model to compute individual PFF WAR and roster-summed team strength priors for NFL game lines or props. This is rejected because PFF play-by-play grades and snap participation data are expensive proprietary feeds prohibited under beezy's zero-new-paid-data budget rule, PFF WAR is a standalone retrospective/season-to-season valuation metric (r = 0.50 year-over-year team wins correlation) with zero market-anchored calibration, and NFL serving is gated out pending the Nov 24 holdout.

The gate or spike that proves it: No spike warranted; violates hard budget and architecture constraints on its face.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone rating without market consensus offset), Doctrine 3 (NFL gated pending Nov 24), Doctrine 7 (standalone models killed), and Doctrine 8 (budget is reallocation only, no new paid data sources).

6. Player-VAEP-Adjusted Maher Poisson Soccer Models and XGBoost/MCTS Rest-Rotation Policies

Verdict: REJECT

Papers cited: Everett et al. (2024), "The Strain of Success: A Predictive Model for Injury Risk Mitigation and Team Success in Soccer" (MIT Sloan 2024).

The change in one paragraph: Replace or augment soccer match pricing with a player-level Maher Poisson scoreline model weighted by summed player VAEP ratings, or use an XGBoost injury-risk + Monte Carlo Tree Search (MCTS) season-MDP solver to anticipate lineup rests in beezy's availability/minutes gates. Standalone soccer Dixon-Coles (c = 0) and standalone models are already killed under Doctrine 7, and Everett et al.'s own validation provides zero new evidence to resurrect them: their player-VAEP Maher Poisson model actually degraded out-of-sample log-loss relative to the standard team-level Maher Poisson baseline (0.915 ± 0.020 vs. 0.910 ± 0.018). Likewise, their XGBoost injury model relies on proprietary StatsBomb event data plus GNN spatial imputation to beat a constant historical injury-rate heuristic by just 0.0024 log-loss (0.1676 vs. 0.1700), and their Experiment 2 proves real-world managers follow myopic greedy lineups rather than MCTS rest schedules.

The gate or spike that proves it: No spike warranted; soccer Poisson modeling remains killed under Doctrine 7 and availability/minutes attempts remain subject to Doctrine 5's locked same-case grading standard.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone Poisson match model), Doctrine 5 (availability/prose minutes attempts killed in Arm T), Doctrine 7 (attempts to resurrect killed standalone soccer Dixon-Coles/Maher models with worse-than-baseline evidence), and Doctrine 8 (relies on paid StatsBomb event data).

7. HMM Matchup Assignment and LGCP-NMF Spatial Defensive Shot-Suppression Priors for NBA Props

Verdict: REJECT

Papers cited: Franks, Miller, Bornn & Goldsberry (2015), "Characterizing the Spatial Structure of Defensive Skill in Professional Basketball" (MIT Sloan Counterpoints / Annals of Applied Statistics 9(1): 94–121).

The change in one paragraph: Fit a continuous-time Hidden Markov Model ("who's guarding whom" via canonical defender position 0.62 O_t^k + 0.11 B_t + 0.27 H) paired with Log-Gaussian Cox Process and Non-Negative Matrix Factorization (LGCP + NMF) court-zone bases to estimate defender-specific shot-frequency and shot-efficiency suppression on corner and center threes for beezy's NBA threes model. This is rejected because both the HMM matchup inference and defender-distance efficiency model (Dn in feet) strictly require 25Hz optical tracking coordinates of all 10 players and the ball, which beezy does not have and cannot purchase. Moreover, the paper provides no out-of-sample player-prop distribution forecast, no market-consensus offset, and no calibration verification (ECE <= 0.015).

The gate or spike that proves it: No spike warranted under Doctrine 8 ($0 new paid data sources).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone spatial player parameters without market consensus offset), Doctrine 7 (standalone models killed), and Doctrine 8 (requires paid 25Hz optical tracking data).

Auditable Coverage: Irrelevant & Truncated Papers

cervone-2014-expected-possession-value.txt (Cervone, D'Amour, Bornn & Goldsberry 2014/2016, "A Multiresolution Stochastic Process Model for Predicting Basketball Possession Outcomes"): Irrelevant to beezy. Models continuous within-possession Expected Possession Value (ν_t) from 25Hz NBA optical tracking data (1B+ space-time observations across 461 players, requiring 461 processors × 18h + 120GB RAM per transition type). Inapplicable to pre-game market-anchored prop residuals (Doctrine 1), outputs standalone player ratings (EPVA, SATIS, killed under Doctrine 7), and depends on paid 25Hz tracking + HPC compute (Doctrine 8).

ganeshapillai-2014-in-game-decision-making-mlb.txt (Ganeshapillai & Guttag 2014, "A Data-driven Method for In-game Decision Making in MLB"): Irrelevant to beezy (and truncated at page 2 in sloan-papers-ALL.txt). Trains a standalone pitcher-specific regularized linear classifier on 2006–2010 pitch-by-pitch data to advise MLB managers when to pull a starting pitcher from the 5th inning onward in close games—an in-game managerial bullpen tool with no market odds offset (Doctrines 1 & 7).

Missing / truncated files referenced in prompt header (Rosenbaum 2004 82games APM supplement and Sloan archive papers alphabetically after ganeshapillai-2014): sloan-papers-ALL.txt cuts off mid-paragraph on page 2 of ganeshapillai-2014-in-game-decision-making-mlb.txt; Rosenbaum (2004) and any subsequent papers were absent from the delivered archive and are excluded from rulings until supplied.
