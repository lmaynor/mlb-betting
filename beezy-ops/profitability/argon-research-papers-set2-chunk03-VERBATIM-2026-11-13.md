# Argon verbatim: research papers consult, set 2, chunk 03 (Entine; Fearnhead; Feng; Gramacy; Grassetti) — ran 22:58-23:01 CT, Nov 13, 2026

Nothing in set2-chunk-03.txt implies a concrete architecture or model change beezy should adopt (0 ADOPT, 5 REJECT, 0 NEEDS-LUC). All five papers evaluate standalone, non-market-anchored rating or outcome models (four retrospective on/off or rest regressions and one EPL market-odds inversion study) with zero out-of-sample closing-line residual tests and zero calibration verification against beezy's ECE ≤ 0.015 bar.

1. NBA Differential Rest (Rest = 0, 1, 2, 3+) and Road-Trip Length Covariates

Verdict: REJECT

Papers cited: Entine & Small (2008), "The Role of Rest in the NBA Home-Court Advantage" (entine-2008-role-rest-nba-home-court.txt, Journal of Quantitative Analysis in Sports 4(2): Art. 6).

The change in one paragraph: Add discrete rest-day indicators (0, 1, 2, 3+ days off), home/road rest interaction terms, or road-trip game count (1st, 2nd, 3rd, 4th+ consecutive road game) as residual covariates in beezy's NBA game-line or player-prop models. This is rejected because Entine & Small fit a standalone fixed-effects linear and logistic team-strength model on 2,415 pre-load-management NBA games (2004–05 and 2005–06) without betting market odds, showing that rest beyond zero days (Rest = 1 at −0.13 pts, p = 0.87; Rest = 2 at +0.32 pts, p = 0.70) and road-trip length beyond game two (3rd road game p = 0.86; 4th+ road game p = 0.91) have zero statistical effect, while even back-to-back (Rest = 0) win-odds impact (exp(β1) = 0.75, 95% CI [0.53, 1.06]) misses 5% significance and is heavily priced into modern multi-book consensus lines. Furthermore, the paper models full-game scoring margin rather than NBA player props (threes and rebounds only under Doctrine 3).

The gate or spike that proves it: No spike warranted under Doctrine 8; any future back-to-back residual feature for NBA threes or rebounds would have to improve held-out walk-forward log-loss over the locked de-vigged consensus offset with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone team-strength model without de-vigged multi-book consensus offset), Doctrine 3 (NBA live signal is restricted to threes and rebounds props, not game margins), and Doctrine 7 (standalone models killed).

2. Offense/Defense-Split Gaussian Stint APM with Cross-Season AR(1) State Transitions (Touches Failed On/Off Minutes & Killed Standalone Tracks)

Verdict: REJECT

Papers cited: Fearnhead & Taylor (2011), "On Estimating the Ability of NBA Players" (fearnhead-2011-estimating-ability-nba-players.txt, Journal of Quantitative Analysis in Sports 7(3) / arXiv:1008.0705).

The change in one paragraph: Implement Fearnhead & Taylor's stint-level Gaussian points-per-100-possessions regression with separate offensive (αi) and defensive (βi) player ratings and cross-season AR(1) shrinkage (αi(t) = pαi(t−1) + (1−p)μα + sαϵi, p = 0.83) to estimate teammate-absence or on/off adjustments in beezy's NBA prop or minutes models. Both underlying tracks are already killed or failed (Doctrine 5: Minutes Program on/off ridge refit Arm S cut error 6.7% against a 10% bar and Arm T was killed; Doctrine 7: standalone models killed) and must not be resurrected. The exact new evidence the paper adds—that defensive stint ratings have tighter league variance than offensive ratings (σβ = 1.82 vs. σα = 2.55) and that per-40 box-score stats explain R² = 0.41 of offensive rating but only R² = 0.03 of defensive rating on 2006–2009 NBA data—is purely descriptive award-ranking analysis (naming Lamar Odom 2009 DPOY) with ~10% dropped stints from substitution-log errors, zero out-of-sample game/prop/minutes validation, and zero market consensus offset.

The gate or spike that proves it: No spike warranted; any future NBA minutes or absence feature must be graded on the locked same-case rebuilt frame (Doctrine 5) and clear the 10% error-reduction bar before touching prop features.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone rating without market consensus offset), Doctrine 5 (on/off minutes attempts already failed pre-registered bars), and Doctrine 7 (standalone non-market-anchored models killed).

3. Dynamic Market-Implied Skellam Inversion & Zero-Inflated Draw Calibration (Touches Killed Soccer Track)

Verdict: REJECT

Papers cited: Feng, Polson, & Xu (2016/2017), "The Market for English Premier League (EPL) Odds" (feng-2016-market-english-premier-league-epl.txt, arXiv:1604.03614v5).

The change in one paragraph: Re-open beezy's soccer track by inverting correct-score odds matrices via constrained least-squares moment matching (min_{λA_t, λB_t ≥ 0} D_E² + D_V²) to extract implied scoring intensities and game implied volatility (σ_IV,t = λ̂A_t + λ̂B_t), or port Skellam goal-difference inversion to beezy's live alt-ladder pricing. Standalone soccer modeling was killed under Doctrine 7 (c = 0) and is not resurrected here. The exact new evidence Feng et al. add actually reinforces the kill: across 1,520 EPL matches (2012–2016), closing 1X2 market odds closely match empirical win frequencies (confirming market efficiency with zero betting ROI or positive residual slope c > 0 demonstrated), while extracting implied probabilities from a correct-score matrix requires a zero-inflation adjustment (θ = 0.12 or p = 0.04) because a plain two-parameter Skellam law systematically underestimates draws and suffers right-tail vig distortion on extreme scorelines. Porting Skellam inversion to beezy's active alt ladders is likewise unwarranted because beezy's validated signals are player props (threes, rebounds, goalie saves, SOG) rather than low-scoring game margins, and the paper validates correct-score calibration on only 18 EPL matches and 1 live game.

The gate or spike that proves it: No spike warranted unless Luc explicitly reopens soccer; under Doctrines 1 and 7, any soccer test would require de-vigged multi-book/Pinnacle consensus log-odds as a fixed offset, held-out walk-forward c > 0, and ECE ≤ 0.015.

Doctrine conflicts: Directly touches Doctrine 7 ("Killed, do not resurrect without new evidence: standalone soccer Dixon-Coles (c = 0); ... standalone (non-market-anchored) models anywhere searched") and conflicts with Doctrine 1 (no residual learner or calibration bar against closing lines).

4. Goal-Level Gamma-Lasso (L1) On-Ice Logistic Regression & Pairwise Interactions for NHL

Verdict: REJECT

Papers cited: Gramacy, Jensen, & Taddy (2013), "Estimating Player Contribution in Hockey with Regularized Logistic Regression" (gramacy-2013-estimating-player-contribution-hockey-regularized.txt, Journal of Quantitative Analysis in Sports 9(1) / arXiv:1209.5026v2).

The change in one paragraph: Fit a Bayesian Gamma-Lasso (L1, E[λj] = 15) logistic regression over 6-on-6 on-ice player and goalie indicators for even-strength goals (textir / reglogit), optionally expanded with pairwise skater-skater interaction columns, to estimate NHL player or goalie quality covariates for beezy's NHL prop models. This is rejected because the model estimates retrospective conditional log-odds given that an even-strength goal occurred on 2007–2011 NHL data without a market consensus offset, out-of-sample predictive validation, or calibration check (ECE ≤ 0.015). Under Doctrine 3, beezy's trained NHL live signal is restricted strictly to goalie saves (with SOG as the validated soft-layer public beat under Doctrine 4, and skater goals/assists/points display-only plus shadow), whereas Gramacy et al. shrink >90% of skaters and goalies (including Roberto Luongo) to β̂j = 0 and confirm in Appendix B that expanding to ~27,000 pairwise player interactions yields only 4 non-zero pairs while leaving individual player ratings unchanged.

The gate or spike that proves it: No spike warranted under Doctrine 8; any new NHL covariate must target goalie saves or SOG on top of the de-vigged consensus offset and beat held-out walk-forward log-loss with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone goal-parity model with no market consensus offset), Doctrine 3 (NHL live trained signal is goalie saves only; skater goal metrics are display-only/shadow), and Doctrine 7 (standalone models killed).

5. Bayesian Half-Normal Extended RAPM (ME-RAPM / GME-RAPM) & 5-Man Lineup Synergy Terms (Touches Failed On/Off Minutes & Killed Standalone Tracks)

Verdict: REJECT

Papers cited: Grassetti, Lambardi di San Miniato, & Mameli (2026), "Revisiting player contributions in regularized adjusted plus-minus models: an application on NBA historical data" (grassetti-2026-revisiting-player-contributions-regularized-adjusted.txt, Journal of Quantitative Analysis in Sports 22(3): 307–323).

The change in one paragraph: Implement full-MCMC Bayesian half-normal Extended RAPM (ME-RAPM) or home/away-split GME-RAPM in Stan with separate 5-man lineup synergy random effects (μ ∼ N(0, σμ² I_L)) to adjust NBA player projections for lineup composition or home/away splits. Both underlying tracks are already failed or killed (Doctrine 5: pooled on/off minutes refit Arm S failed its 10% bar at 6.7%; Doctrine 7: standalone models killed) and must not be resurrected. The exact new evidence Grassetti et al. add across 21 NBA seasons (2002–03 to 2022–23) actually argues against modeling lineup interactions: 5-man lineup synergy variance (σμ) has decayed to near zero in the modern NBA (log σμ = −0.042, 95% CI [−2.916, 1.299] in 2022–23, spiking only temporarily during the fanless 2019–20 COVID bubble), confirming modern NBA lineups behave additively. Moreover, their half-normal constraint and home/away parameter split degrade in-sample ELPD relative to standard E-RAPM (−221,975.5 and −222,001.4 vs. −221,973.7), drop home-away player correlation to R = 0.37, rely on licensed BigDataBall play-by-play data, and include zero market-odds or out-of-sample predictive tests.

The gate or spike that proves it: No spike warranted; any future NBA player-absence or rotation covariate must use already-banked free feeds and pass same-case grading on the locked rebuilt frame (Doctrine 5) or held-out market-residual log-loss on threes and rebounds (Doctrines 1 and 3).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone shift-margin model without market consensus offset), Doctrine 5 (pooled on/off attempts failed pre-registered bars), Doctrine 7 (standalone models killed), and Doctrine 8 (relies on licensed BigDataBall data; no new paid data sources).

Auditable Coverage of set2-chunk-03.txt

Irrelevant papers omitted from numbered rulings: 0 papers (all 5 papers in set2-chunk-03.txt—entine-2008-role-rest-nba-home-court.txt, fearnhead-2011-estimating-ability-nba-players.txt, feng-2016-market-english-premier-league-epl.txt, gramacy-2013-estimating-player-contribution-hockey-regularized.txt, and grassetti-2026-revisiting-player-contributions-regularized-adjusted.txt—address NBA, NHL, or EPL soccer modeling and were evaluated directly in Rulings 1–5 above).
