# Argon verbatim: research papers consult, set 1, chunk 06 (Schuckers THoR 2013; Shah 2021; Shu 2016; Sill 2010; Silver 2021; Stephanos 2025; irrelevant: Skinner 2010, Skinner 2011, Tenan 2023, Wang 2026) — ran 23:38-23:43 CT, Nov 13, 2026
# Chat: https://gemini.google.com/app/03c34c023c9cda2c

Nothing in the attached 10-paper chunk (set1-chunk-06.txt) implies a concrete architecture or model change beezy should adopt (0 ADOPT, 6 REJECT, 0 NEEDS-LUC, plus 4 auditable irrelevant papers). Every modeling paper in this batch builds either a standalone, non-market-anchored player/team rating system or a simulator dependent on proprietary optical tracking or shift-level matrices barred by Doctrine 8, with zero closing-line log-loss benchmarks and zero probability calibration checks against beezy's ECE ≤ 0.015 bar.

1. Total Hockey Rating (THoR) On-Ice Ridge Regression and Rink Shot-Coordinate Adjustments for NHL Props

Verdict: REJECT

Papers cited: Schuckers & Curro (2013), "Total Hockey Rating (THoR): A comprehensive statistical rating of National Hockey League forwards and defensemen based upon all on-ice events" (schuckers-2013-total-hockey-rating-thor.txt, MIT Sloan 2013).

The change in one paragraph: Fit a shift- and event-level ridge regression on NHL play-by-play events (lumping takeaways and giveaways into turnovers, applying rink-specific cumulative distribution function adjustments to shot x, y coordinates, controlling for home ice and offensive/neutral/defensive zone starts, and valuing plays by net 20-second goal probability NP20) to produce skater two-way impact features for beezy's NHL prop models. This is rejected on four grounds: first, THoR is a standalone even-strength goal-differential rating (Wins Above Average) with no de-vigged multi-book consensus offset, violating Doctrine 1 and Doctrine 7; second, beezy's live NHL trained signal under Doctrine 3 is goalie saves only (with skater goals/assists/points display-only plus shadow), whereas THoR models forwards and defensemen exclusively and excludes goaltenders; third, beezy's own ridge on/off refit (Arm S) already failed its pre-registered 10% error-reduction bar (Doctrine 5), and THoR tunes its ridge penalty λ on an internal traded-player stability ratio (Γ = 0.12) rather than out-of-sample predictive log-loss; and fourth, while the paper's rink-bias adjustments (demonstrating that Madison Square Garden shot coordinates are skewed and that 10 additional offensive-zone starts per game add ~5.4 goals per season) are sound data-hygiene notes, beezy's live SOG and saves pipelines do not ingest 12-skater shift-by-shift matrices, making a shift-matrix pipeline exceed a one-day spike without an unmet need on saves.

The gate or spike that proves it: No build warranted under Doctrine 8; any future NHL skater or goalie feature derived from play-by-play context must enter as a residual covariate inside a market-anchored logit model (Doctrine 1) and clear a statistically significant paired closing log-loss gain (p < 0.05), ECE ≤ 0.015, and positive soft-layer blend ROI at the 3 to 12 pp gate (Doctrine 4).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone player rating with no consensus log-odds offset or ECE check), Doctrine 3 (NHL live trained signal is goalie saves only; THoR omits goalies), Doctrine 5 (ridge on/off regression already failed its pre-registered bar in Arm S), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (exceeds a one-day spike without free banked shift matrices).

2. Standalone Poisson + Random Forest λ and Reset-Bankroll Kelly Optimization for European Soccer

Verdict: REJECT (Touches Killed Soccer Track)

Papers cited: Shah, Hyman, & Samangy (2021), "A Poisson Betting Model with a Kelly Criterion Element for European Soccer" (shah-2021-poisson-betting-model-kelly-soccer.txt).

The change in one paragraph: Reopen beezy's soccer modeling track by predicting home and away expected goals (λ_home, λ_away) via Random Forest regression on cumulative match statistics (goals, shots, shots on target, fouls, corners, yellow/red cards), computing 1X2 match probabilities from independent truncated Poisson scoreline matrices (0–0 to 5–5), and staking via multi-outcome Kelly log-bankroll maximization (KCO > 2.0 or 2.1). Standalone soccer modeling was killed under Doctrine 7 (c = 0) and is not resurrected here. The exact new evidence Shah et al. add does not overcome that kill and suffers from severe evaluation flaws: across 2018 and 2019 Big-5 European league matches after Game Week 13, the authors report +119.48% backtest yield at KCO > 2.0 (1,164 bets) and +226.68% to +291.45% in 2019 Bundesliga (only 26 bets at KCO > 2.1), but they never identify the odds source or control for best-line shopping, reset bankroll to $100 on every single match, allow simultaneous two-sided bets on Home and Away (paying double vig on mutually exclusive 1X2 outcomes), omit injuries and lineups (admitted in Section 7.2), use independent Poisson without even Dixon-Coles low-score correlation (admitted in Section 7.1), and provide zero market-anchored residual slope (c > 0), closing-line log-loss, or ECE calibration metrics.

The gate or spike that proves it: No spike warranted unless Luc explicitly reverses the soccer kill; under Doctrine 7 and Doctrine 1, any future soccer test would require de-vigged multi-book/Pinnacle consensus log-odds as a fixed offset, strict walk-forward validation with line-shopping controls, a statistically significant positive residual slope (c > 0) vs. closing lines, and ECE ≤ 0.015.

Doctrine conflicts: Directly hits Doctrine 7 ("Killed, do not resurrect without new evidence: standalone soccer Dixon-Coles (c = 0); ... standalone (non-market-anchored) models anywhere searched") and conflicts with Doctrine 1 (standalone model with no consensus offset or ECE check) and Doctrine 4 (no separation of closing-line beat vs. soft-book odds).

3. Per-Pitch GAM/GMM Arsenal/Zone Rating for MLB Pitcher Projections

Verdict: REJECT

Papers cited: Shu (2016), "Arsenal/Zone Rating: A PitchF/X based pitcher projection system" (shu-2016-arsenal-zone-rating-pitcher-projection.txt, MIT Sloan 2016).

The change in one paragraph: Build a per-pitch PITCHf/x/Statcast projection pipeline combining Gaussian Mixture Model pitch classification, Generalized Additive Model thin-plate splines over pitch velocity and Magnus movement (Arsenal Rating), height-standardized strike-zone grid run values (Zone Rating), park/defense regressions, and age/20-inning shrinkage to generate MLB pitcher prop and game-line features. This is rejected because Shu's model is a standalone full-season RA/9 projection engine evaluated strictly on season-level R² and RMSE (R² = 0.2017, RMSE = 0.864 standalone; R² = 0.2693, RMSE = 0.812 in a 50/50 blend with cFIP) across 181 non-traded starting pitchers (2012–2014) with ≥ 1,500 prior-season pitches, excluding relievers, rookies, and traded pitchers. It includes zero betting market lines, zero closing-line log-loss comparison, and zero probability calibration check (ECE <= 0.015), while modern MLB consensus odds already price public Stuff+/Location+/Pitching+ derivatives of this exact methodology, and building a multi-million-pitch spline/GMM pipeline during the MLB off-season violates Doctrine 8.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future MLB pitch-physics feature would have to enter as a residual covariate on top of de-vigged MLB consensus log-odds (Doctrine 1) and clear paired closing log-loss (p < 0.05) and ECE ≤ 0.015 on held-out MLB closing lines.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone RA/9 projection rather than a market-anchored log-odds residual), Doctrine 7 (standalone models killed), and Doctrine 8 (multi-day per-pitch modeling build without a justified spike).

4. L2-Regularized Stint Adjusted Plus-Minus (RAPM) for NBA Team Margin and Lineup Adjustments

Verdict: REJECT (Touches Failed Minutes/On-Off Track & Killed Standalone Models)

Papers cited: Sill (2010), "Improved NBA Adjusted +/- Using Regularization and Out-of-Sample Testing" (sill-2010-improved-nba-adjusted-plus-minus-rapm.txt, MIT Sloan 2010).

The change in one paragraph: Fit a possession-weighted ridge regression (min Σ p_i (t_i − w·x)² + λ‖w‖²) across substitution-free NBA game stints to estimate per-100-possession player on/off ratings for NBA game-line or player-prop lineup adjustments. This is rejected because beezy already tested a ridge on/off refit (Arm S) on its locked minutes frame—which failed its pre-registered 10% error-reduction bar (cutting error by 6.7%, Doctrine 5)—and Sill (2010) adds no new mechanism beyond standard L2 stint shrinkage (λ = 2000–3000, reducing March–April 2008–09 game-margin RMSE from 12.76 unregularized to 11.54 one-year / 11.47 three-year against a 12.58 trivial home-court baseline). Moreover, RAPM predicts full-game team point differential conditioned on realized substitution patterns without a de-vigged market offset, without pre-game rotation forecasting, and without mapping to beezy's sole active NBA prop signals (threes and rebounds, Doctrine 3).

The gate or spike that proves it: No spike warranted; any future NBA minutes or absence feature must be graded on beezy's locked same-case frame and beat the 10% error-reduction bar that Arm S failed (Doctrine 5), while prop features must improve held-out closing log-loss on NBA threes/rebounds with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone team-margin rating with no consensus offset), Doctrine 3 (NBA live signal is threes and rebounds props only), Doctrine 5 (ridge on/off regression already failed its pre-registered bar in Arm S), and Doctrine 7 (standalone models killed).

5. Neural Plate-Appearance Classifier (Singlearity-PA) and 24-State Markov Inning Simulator for MLB

Verdict: REJECT

Papers cited: Silver & Huffman (2021), "Baseball Predictions and Strategies Using Explainable AI" (silver-2021-baseball-predictions-explainable-ai.txt).

The change in one paragraph: Train an 87-feature, 2-hidden-layer neural network on Statcast plate-appearance data to predict 21-class PA outcome probabilities (Singlearity-PA) and chain those transition matrices through a 24-state base-out Markov simulator (Singlearity-Markov) to price MLB batter props or early-inning totals. This is rejected because both components are standalone outcome models with zero de-vigged multi-book consensus offset (violating Doctrine 1 and Doctrine 7), and the paper's own empirical results show that unadjusted Singlearity-Markov systematically underpredicts first-inning runs by 12–15% (omitting stolen bases, wild pitches, and multi-base advancement errors) and actually loses to naive prior-year league RE24 on first-inning run RMSE (0.98644 vs. 0.98412 across 2017–2020), beating RE24 by just 0.0022 runs (0.98192) only after an ad-hoc prior-year scalar multiplier (+15.3%). Constructing an 87-feature Statcast neural network and Markov simulator during the MLB off-season without closing-line residual validation violates Doctrine 8.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future MLB matchup interaction feature would have to enter a market-anchored residual model (Doctrine 1) and clear paired closing log-loss (p < 0.05) and ECE ≤ 0.015 on held-out MLB closing lines.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone neural/Markov model without market consensus log-odds offset or ECE calibration), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (multi-day neural build without a cheap spike).

6. Voronoi Court-Realty Rebound Rate Over Expected (RROE) for NBA Rebounds Props

Verdict: REJECT

Papers cited: Stephanos et al. (2025), "Enhancing NBA True Shot Charts: A Probabilistic Spatial Approach to Rebounding and Possession Value" (stephanos-2025-nba-true-shot-charts-possession-value.txt, MIT Sloan 2025).

The change in one paragraph: Compute player-level Rebound Rate Over Expected (RROE, comparing actual rebounds against expected rebound ownership from shot-release Voronoi tessellations overlaid on an empirical missed-shot rebound hexmap) as a residual feature for beezy's active NBA rebounds prop model. Although NBA rebounds is one of beezy's two live NBA signal stats under Doctrine 3, this is rejected because computing shot-release Voronoi cells and rebound-landing hexmaps requires proprietary NBA optical player-location tracking data ("provided courtesy of the NBA") that beezy neither banks nor can purchase under Doctrine 8 (budget is reallocation only, no new paid data sources). Furthermore, the paper fits a single pooled rebound hexmap on just 10 NBA games from 2023–24, reports zero out-of-sample player rebound projections, market-anchored log-loss gains, or ECE calibration metrics, and demonstrates in Section 4.3.3 that RROE systematically undervalues box-out bigs (Nikola Jokić, Brook Lopez, Rudy Gobert) while over-crediting teammates who collect uncontested space rebounds.

The gate or spike that proves it: No spike warranted under Doctrine 8 ($0 new paid optical tracking feeds); any future NBA rebounds feature must rely on free, already-banked data and beat the locked NBA rebounds residual model on held-out closing log-loss (p < 0.05), ECE ≤ 0.015, and soft-layer ROI at the 3 to 12 pp gate.

Doctrine conflicts: Conflicts with Doctrine 8 (hard dependency on proprietary NBA optical tracking data), Doctrine 1 (uncalibrated 10-game spatial metric with no consensus log-odds offset), and Doctrine 7 (standalone spatial rating).

Irrelevant Papers (Auditable Coverage of set1-chunk-06.txt)

skinner-2010-price-of-anarchy-basketball.txt — Brian Skinner (2010/2011), "The price of anarchy in basketball" (JQAS 6(1): Art. 3). Irrelevant to beezy: Purely theoretical traffic-network game-theory essay on offensive shot allocation ("Price of Anarchy" and Braess's Paradox / "Ewing Theory") explicitly described by the author (Section IV) as a plausibility argument unsupported by statistical evidence, with zero betting markets or predictive models.

skinner-2011-scoring-strategies-underdog.txt — Brian Skinner (2011), "Scoring Strategies for the Underdog: A general, quantitative method for determining optimal sports strategies" (MIT Sloan 2011). Irrelevant to beezy: In-game coaching/play-calling variance optimization study (using binomial distributions and a CLT Z-score rule to decide when trailing/leading teams should shoot more threes, throw Hail Marys, stall, or use Hack-a-Shaq) with zero pre-game betting odds, player-prop distributions, or market-residual features.

tenan-2023-causal-inference-defender-proximity.txt — Matthew S. Tenan & Ali R. Rezai (2023), "Player Tracking Facilitates Valid Causal Inference: The Average Treatment Effect of Defender Proximity on Scoring" (MIT Sloan 2023). Irrelevant to beezy: Collegiate men's basketball causal-inference methodology study using proprietary stadium-installed ShotTracker millimeter sensors to estimate the Average Treatment Effect of closest-defender distance on shot make probability—covering an unmodeled league (NCAAB), relying on proprietary sensor telemetry barred by Doctrine 8, and containing zero market odds.

wang-2026-hoopeval-player-action-evaluation.txt — Wang et al. (2026), "HoopEval: Individual Player Action Evaluation via Deep Reinforcement Learning" (MIT Sloan 2026). Irrelevant to beezy: Offline multi-agent reinforcement learning possession critic (Graph Attention Network + Conservative Q-Learning) trained on 2015–16 NBA 25Hz SportVU tracking data to evaluate frame-by-frame on-ball and off-ball tactical movements—dependent on paid 25Hz optical tracking barred by Doctrine 8 and devoid of betting lines or pre-game prop forecasts.
