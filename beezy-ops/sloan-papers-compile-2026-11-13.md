# Sloan papers compile: outcome report (2026-11-13)

Deliverable: `sloan-papers-beezy.zip` (69.9 MB), containing 46 verified PDFs + MANIFEST.md.

- Sloan archive swept: 190 paper pages (2010-2026), every title screened against the beezy relevance criteria, abstracts read where titles were ambiguous.
- Included: 45 Sloan papers + 1 non-Sloan supplement (Rosenbaum 2004, supplied by Luc, labelled as a supplement in the manifest).
- Of the six originally named papers: five are in the ZIP (Sill; Franks et al.; Cervone et al.; Graham, Diamonds on the Line; Shah/Hyman/Samangy, Poisson/Kelly). Engelmann could not be obtained in full text (paywalled book chapter; detail in "Not obtained" below).
- Substitutions, stated openly in the manifest: Cervone is included as the arXiv/JASA journal version (task allowed); Franks "Counterpoints" is included as the same authors' Annals of Applied Statistics 2015 journal version because the Sloan PDF could not be located anywhere.
- Every PDF verified: real PDF, openable, page count > 0, first-page title match. Six Sloan files are Sloan's anonymized competition versions (no author names in file; authorship per Sloan pages). The 2022 Football Endgame paper is posted by Sloan only as DOCX and was converted to PDF. The Rosenbaum supplement was rendered from HTML to PDF (managed Chromium was policy-blocked headless, so LibreOffice was used) and verified to contain the full article and all ratings tables.
- No Argon consultation was run; the ZIP returns to the parent for that step.

---

# Sloan Sports Analytics Conference papers: beezy-relevant compile

Compiled November 13, 2026 for an Argon (Gemini) consultation on beezy model improvements.
Contents: 45 MIT Sloan Sports Analytics Conference papers plus 1 clearly labelled non-Sloan supplement (46 PDFs).

## Screening

Archive scanned: the full research-paper archive on sloansportsconference.com, 190 paper pages (2010-2026). Per year: 2010: 3, 2011: 5, 2012: 5, 2013: 8, 2014: 7, 2015: 7, 2016: 9, 2017: 8, 2018: 9, 2019: 20, 2020: 22, 2021: 16, 2022: 14, 2023: 14, 2024: 14, 2025: 15, 2026: 14. Every title was screened, and abstracts were read wherever the title was ambiguous. Note: the current website archive is thinner for 2010-2011 than those conferences were historically; the sweep covers everything the archive currently lists.

Inclusion criteria (any one suffices): sports betting markets or market efficiency; prediction, calibration, or forecast evaluation; NBA player impact, minutes, rotations, or lineup effects; NBA/NHL/NFL/MLB prop-relevant modeling (player or game outcomes, shots on goal, saves, totals); in-game win probability; availability, injuries, or rest; bet sizing, Kelly, or bankroll; closing-line value or line movement. Excluded: pure business, ticketing, sponsorship, media, fantasy-roster, and front-office salary/draft papers, unless a modeling method transfers.

Result: 45 Sloan papers included (the six originally named papers are all represented; one of them, Engelmann, could not be obtained in full text and is documented under "Not obtained" below), plus 1 supplement supplied by Luc.

Verification: every PDF in this ZIP was checked as a real PDF (magic bytes), opened, page-counted, and matched on first-page title against the intended paper; author names were matched where the file carries them. Six Sloan-posted PDFs are the anonymized research-paper-competition versions (Bettor Up; Estimating Positional Plus-Minus in the NBA; Deep Reinforcement Learning for NBA Player Valuation; Doinkalytics; Tackling Causality; Transformer-Based Baseball Modeling): Sloan strips author names from those files for blind judging, so authorship for those six is per the Sloan paper pages. One paper (Football Endgame, 2022) is posted by Sloan only as a DOCX; it was converted to PDF with LibreOffice and the conversion verified.

## Papers

### 1. Picking the Difference Makers for the All-NBA Teams
- File: `rosenbaum-2004-adjusted-plus-minus-82games.pdf`
- Authors: Dan T. Rosenbaum
- Year: 2004
- Pages: 12
- Source: https://www.82games.com/comm30.htm (82games.com, April 30, 2004)
- Why included: SUPPLEMENT, not a Sloan paper. Supplied by Luc: a foundational adjusted plus/minus paper (hybrid APM plus box-score statistical index) and the direct ancestor of the Sill RAPM paper in this set. The source page is HTML; rendered to PDF with LibreOffice and verified to contain the full article text and all ratings tables (a one-page title sheet was prepended because the article title appears only in the page's HTML title tag; the article runs on the page under the heading "Measuring How NBA Players Help Their Teams Win").

### 2. Improved NBA Adjusted +/- Using Regularization and Out-of-Sample Testing
- File: `sill-2010-improved-nba-adjusted-plus-minus-rapm.pdf`
- Authors: Joseph Sill
- Year: 2010
- Pages: 7
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807d7_SSAC10%20-%20Basketball_Sill.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/improved-nba-adjusted-using-regularization-and-out-of-sample-testing
- Why included: Foundational RAPM paper (named paper #1): ridge-regularized adjusted plus-minus validated out of sample; the ancestor method for NBA player-impact ratings behind player props.

### 3. The price of anarchy in basketball
- File: `skinner-2010-price-of-anarchy-basketball.pdf`
- Authors: Brian Skinner
- Year: 2010
- Pages: 9
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807db_SSAC10%20-%20THE%20PRICE%20OF%20ANARCHY%20IN%20BASKETBALL.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/the-price-of-anarchy-in-basketball
- Why included: Game-theoretic efficiency of shot/usage allocation in basketball; informs usage-distribution assumptions in player prop models.

### 4. Beyond Pythagorean expectation: How run distributions affect win percentage
- File: `whisnant-2010-beyond-pythagorean-expectation.pdf`
- Authors: Kerry Whisnant
- Year: 2010
- Pages: 21
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807d6_SSAC10%20-%20beyondpyth-paper_2.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/beyond-pythagorean-expectation-how-run-distributions-affect-win-percentage
- Why included: Win expectation from full run distributions instead of the Pythagorean formula; calibration baseline for team-strength and totals models.

### 5. How Much Trouble is Early Foul Trouble? Strategically Idling Resources in the NBA
- File: `maymin-2011-early-foul-trouble.pdf`
- Authors: Allan Maymin
- Year: 2011
- Pages: 16
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807d3_SSAC11%20-%20Maymin%20Maymin%20and%20Shen%20-%20Early%20Foul%20Trouble%20-%20IJSF%202012.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/how-much-trouble-is-early-foul-trouble
- Why included: Quantifies how early foul trouble changes minutes and performance; availability and minutes modeling for NBA props.

### 6. DIGR: A Defense Independent Rating of NHL Goaltenders using Spatially Smoothed Save Percentage  Maps
- File: `schuckers-2011-digr-nhl-goaltender-rating.pdf`
- Authors: Michael E. Schuckers
- Year: 2011
- Pages: 8
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807d0_SSAC11%20-%20DIGR.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/digr-a-defense-independent-rating-of-nhl-goaltenders-using-spatially-smoothed-save-percentage-maps
- Why included: Defense-independent NHL goaltender rating from spatially smoothed save-percentage maps; direct input to saves and goals-against props and goalie adjustments.

### 7. Scoring Strategies for the Underdog: A general, quantitative method for determining  optimal sports strategies
- File: `skinner-2011-scoring-strategies-underdog.pdf`
- Authors: Brian Skinner
- Year: 2011
- Pages: 8
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807ce_SSAC11%20-%20Scoring%20Strategies%20for%20the%20Underdog.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/scoring-strategies-for-the-underdog
- Why included: Optimal variance/risk strategy for underdogs; relevant to totals construction and upset pricing.

### 8. Deconstructing the Rebound with Optical Tracking Data
- File: `maheswaran-2012-deconstructing-the-rebound.pdf`
- Authors: Rajiv Maheswaran
- Year: 2012
- Pages: 7
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807a4_SSAC12%20-%20108-sloan-sports-2012-maheswaran-chang_updated.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/deconstructing-the-rebound-with-optical-tracking-data
- Why included: Decomposes rebounding into positioning and conversion with optical tracking; NBA rebound prop modeling.

### 9. Going for Three: Predicting the Likelihood of Field Goal Success with Logistic Regression
- File: `clark-2013-going-for-three.pdf`
- Authors: Torin K. Clark
- Year: 2013
- Pages: 14
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807cf_SSAC13%20-%20Going%20for%20Three.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/going-for-three
- Why included: Logistic-regression model of field-goal success driving the league-wide shift to three-point shooting; shot-mix context for scoring props.

### 10. The Dwight Effect:  A New Ensemble of Interior Defense Analytics for the NBA
- File: `goldsberry-2013-dwight-effect.pdf`
- Authors: Kirk Goldsberry
- Year: 2013
- Pages: 11
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807ab_SSAC13%20-%20The%20Dwight%20Effect%20A%20New%20Ensemble%20of%20Interior%20Defense%20Analytics%20for%20the%20NBA.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/the-dwight-effect
- Why included: Measures defensive deterrence (shots not taken) from a rim protector with tracking data; opponent suppression effects for player props.

### 11. Total Hockey Rating (THoR): A comprehensive statistical rating of National Hockey League forwards and defensemen based upon all on-ice events
- File: `schuckers-2013-total-hockey-rating-thor.pdf`
- Authors: Michael Schuckers
- Year: 2013
- Pages: 10
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220807a6_SSAC13%20-%20Total%20Hockey%20Rating%20(THoR).pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/total-hockey-rating
- Why included: Total Hockey Rating (THoR): NHL player value from play-by-play regression; impact-rating template transferable to skater props.

### 12. The Hot Hand: A New Approach to an Old “Fallacy”
- File: `bocskocsky-2014-hot-hand-new-approach.pdf`
- Authors: Andrew Bocskocsky
- Year: 2014
- Pages: 10
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2208061b_2014_SSAC_The-Hot-Hand-A-New-Approach.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/the-hot-hand-a-new-approach-to-an-old-fallacy
- Why included: New statistical approach to hot-hand streakiness; informs how much recent form should move prop numbers.

### 13. A Multiresolution Stochastic Process Model for Predicting Basketball Possession Outcomes
- File: `cervone-2014-expected-possession-value.pdf`
- Authors: Dan Cervone, Alex D'Amour, Luke Bornn, Kirk Goldsberry
- Year: 2014
- Pages: 31
- Source: https://arxiv.org/pdf/1408.0777 (arXiv:1408.0777v3, the Journal of the American Statistical Association 2016 version, 111(514), 585-599)
- Why included: Named paper #4: expected possession value (EPV) from a multiresolution stochastic process model on NBA optical tracking data; the core possession-value model behind EPV-style prop features. The Sloan 2014 original was titled "POINTWISE: Predicting Points and Valuing Decisions in Real Time with NBA Optical Tracking Data"; the Sloan PDF was not reachable, so the archival journal version is included, as the task allowed.

### 14. A Data-driven Method for In-game Decision Making in MLB
- File: `ganeshapillai-2014-in-game-decision-making-mlb.pdf`
- Authors: Gartheeban Ganeshapillai
- Year: 2014
- Pages: 7
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080623_2014_SSAC_Data-driven-Method-for-In-game-Decision-Making.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/a-data-driven-method-for-in-game-decision-making-in-mlb
- Why included: Regularized regression predicting pitcher next-inning performance; in-game MLB modeling relevant to live markets.

### 15. Counterpoints: Advanced Defensive Metrics for NBA Basketball (journal version: Characterizing the Spatial Structure of Defensive Skill in Professional Basketball)
- File: `franks-2015-counterpoints-defensive-metrics.pdf`
- Authors: Alexander Franks, Andrew Miller, Luke Bornn, Kirk Goldsberry
- Year: 2015
- Pages: 28
- Source: http://www.lukebornn.com/papers/franks_aoas_2015.pdf (Annals of Applied Statistics 2015, 9(1), 94-121, DOI 10.1214/14-AOAS799; also at https://arxiv.org/pdf/1405.0231)
- Why included: Named paper #3: spatial measurement of NBA defensive skill, the defensive half of player impact. The Sloan "Counterpoints" PDF itself could not be located on the Sloan site or any mirror; this is the same authors' published journal version of that defensive-metrics work, included with the substitution stated openly rather than silently.

### 16. Diamonds on the Line: Profits through Investment Gaming
- File: `graham-2015-diamonds-on-the-line-mlb-betting.pdf`
- Authors: Clayton Graham
- Year: 2015
- Pages: 9
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080624_1045_rppaper_Diamonds%20on%20the%20Line---Body%20of%20Paper%20MITSSAC%202015.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/diamonds-on-the-line-profits-through-investment-gaming
- Why included: Named paper #5: MLB betting model reporting profits, with investment sizing; a direct betting-and-bankroll precedent.

### 17. Graphical Model for Baskeball Match Simulation
- File: `oh-2015-graphical-model-basketball-simulation.pdf`
- Authors: Min-hwan Oh
- Year: 2015
- Pages: 8
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080620_1081_rppaper_graphical-model-baskeball_final_edition.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/graphical-model-for-baskeball-match-simulation
- Why included: Probabilistic graphical model for simulating basketball matches; a game-simulation route to NBA totals and props.

### 18. Assessing the offensive productivity of NHL players using in-game win probabilities
- File: `pettigrew-2015-nhl-offensive-productivity-win-probabilities.pdf`
- Authors: Stephen Pettigrew
- Year: 2015
- Pages: 9
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080628_1028_rppaper_pettigrew%20sloan%20submission.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/assessing-the-offensive-productivity-of-nhl-players-using-in-game-win-probabilities
- Why included: Values NHL offensive production in in-game win-probability units; WP-denominated player impact.

### 19. The Hot-Hand Fallacy: Cognitive Mistakes or Equilibrium Adjustments? Evidence from Major League Baseball
- File: `green-2016-hot-hand-fallacy-mlb.pdf`
- Authors: Brett Green
- Year: 2016
- Pages: 66
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080645_The%20Hot-Hand%20Fallacy.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/the-hot-hand-fallacy-cognitive-mistakes-or-equilibrium-adjustments-evidence-from-major-league-baseball
- Why included: Tests hot-hand effects in MLB hitting, separating belief error from equilibrium adjustment; recent-form weighting in hitter props.

### 20. Accounting for Complementary Skill Sets When Evaluating NBA Players’ Values to a Speci􏰀ic Team
- File: `kuehn-2016-complementary-skill-sets-nba-value.pdf`
- Authors: Joseph Kuehn
- Year: 2016
- Pages: 11
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080648_Accounting%20for%20Complementary%20Skill%20Sets%20when%20Evaluating%20NBA%20Players%27%20Values%20to%20a%20Specific%20Team.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/accounting-for-complementary-skill-sets-when-evaluating-nba-players-values-to-a-speci-ic-team
- Why included: Player value conditional on team fit and complementary skills; lineup/context adjustment for NBA impact metrics.

### 21. Arsenal/Zone Rating: A PitchF/X based pitcher projection system
- File: `shu-2016-arsenal-zone-rating-pitcher-projection.pdf`
- Authors: Pei Zhe Shu
- Year: 2016
- Pages: 12
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2208063c_Arsenal%20Zone%20Rating%20-%20A%20PitchFX%20based%20pitcher%20projection%20system.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/arsenal-zone-rating-a-pitchf-x-based-pitcher-projection-system
- Why included: PITCHf/x-based pitcher projection system (Arsenal/Zone Rating); MLB pitcher forecasting behind strikeout and outs props.

### 22. (batter|pitcher)2vec: Statistic-Free Talent Modeling With Neural Player Embeddings
- File: `alcorn-2018-batter-pitcher-2vec.pdf`
- Authors: Michael A. Alcorn
- Year: 2018
- Pages: 12
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080635_Statistic-Free%20Talent%20Modeling%20With%20Neural%20Player%20Embeddings.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/batter-pitcher-2vec-statistic-free-talent-modeling-with-neural-player-embeddings
- Why included: Neural embeddings of batter/pitcher talent ((batter|pitcher)2vec); representation learning applicable to matchup props.

### 23. High-resolution shot capture reveals systematic biases and an improved method for shooter evaluation
- File: `marty-2018-high-resolution-shot-capture-shooter-evaluation.pdf`
- Authors: Rachel Marty
- Year: 2018
- Pages: 10
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080636_An%20improved%20method%20for%20shooter%20evaluation.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/high-resolution-shot-capture-reveals-systematic-biases-and-an-improved-method-for-shooter-evaluation
- Why included: Shooter evaluation from high-resolution shot data, correcting systematic biases in make probability; shooting prop modeling.

### 24. Volume and Intensity are Important Training Related Factors in Injury Incidence in American Football Athletes
- File: `ward-2018-training-load-injury-incidence-football.pdf`
- Authors: Patrick Ward
- Year: 2018
- Pages: 13
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080644_Volume%20and%20Intensity.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/volume-and-intensity-are-important-training-related-factors-in-injury-incidence-in-american-football-athletes
- Why included: Training volume/intensity vs injury incidence in American football; availability modeling method.

### 25. Training Schedule Confounds the Relationship between Acute:Chronic Workload Ratio and Injury
- File: `bornn-2019-training-schedule-confounds-acwr-injury.pdf`
- Authors: Luke Bornn
- Year: 2019
- Pages: 5
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207faab_Training-Schedule-Confounds-the-Relationship-between-Acute-Chronic-Workload-Ratio-and-Injury.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/training-schedule-confounds-the-relationship-between-acute-chronic-workload-ratio-and-injury
- Why included: Shows schedule confounding undermines the standard ACWR injury-risk predictor; a cautionary methodology paper for availability features.

### 26. Predicting Major League Baseball Strikeout Rates from Differences in Velocity and Movement Among Player Pitch Types
- File: `martin-2019-predicting-mlb-strikeout-rates.pdf`
- Authors: Eric P. Martin
- Year: 2019
- Pages: 12
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207fa9f_Predicting-Major-League-Baseball-Strikeout-Rates-Update.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/predicting-major-league-baseball-strikeout-rates-from-differences-in-velocity-and-movement-among-player-pitch-types
- Why included: Predicts MLB strikeout rates from pitch velocity and movement; a direct strikeout prop model.

### 27. Chuckers: Measuring Lineup Shot Distribution Optimality Using Spatial Allocative Efficiency Models
- File: `sandholtz-2019-chuckers-lineup-shot-distribution.pdf`
- Authors: Nathan Sandholtz
- Year: 2019
- Pages: 13
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207faa7_Chuckers-1.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/chuckers-measuring-lineup-shot-distribution-optimality-using-spatial-allocative-efficiency-models
- Why included: Lineup shot-distribution optimality via spatial allocative efficiency; usage allocation effects relevant to attempts and points props.

### 28. Playing Fast Not Loose: Evaluating team-level pace of play in ice hockey using spatio-temporal possession data
- File: `yu-2019-playing-fast-not-loose-nhl-pace.pdf`
- Authors: David Yu
- Year: 2019
- Pages: 30
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207faa5_HockeyPace.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/playing-fast-not-loose-evaluating-team-level-pace-of-play-in-ice-hockey-using-spatio-temporal-possession-data
- Why included: NHL team pace from spatio-temporal possession data; pace is a direct volume input to shots-on-goal and totals models.

### 29. PFF WAR: Modeling Player Value in American Football
- File: `eager-2020-pff-war-player-value.pdf`
- Authors: Eric Eager, Pro Football Focus
- Year: 2020
- Pages: 14
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207f9e9_Eager_PFF_WAR.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/pff-war-modeling-player-value-in-american-football
- Why included: PFF WAR: player value modeling in American football; impact-rating framework relevant to NFL player markets.

### 30. Bettor Up: Assess, Analyze, and Achieve
- File: `graham-2020-bettor-up-baseball-betting.pdf`
- Authors: Clay Graham (Advantage Analytics)
- Year: 2020
- Pages: 34
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207f9c1_Bettor-Up-1548878-Graham-SSAC20-1.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/bettor-up-assess-analyze-and-achieve
- Why included: Baseball win-probability betting system (Assess, Analyze, Achieve) including stake sizing; a direct betting precedent from an analytics firm.

### 31. NBA Lineup Analysis on Clustered Player Tendencies: A new approach to the positions of basketball & modeling lineup efficiency
- File: `kalman-2020-nba-lineup-analysis-clustered-tendencies.pdf`
- Authors: Samuel Kalman, Purdue University Undergraduate
- Year: 2020
- Pages: 19
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207f926_Kalman_NBA_Line_up_Analysis.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/nba-lineup-analysis-on-clustered-player-tendencies-a-new-approach-to-the-positions-of-basketball-modeling-lineup-efficiency
- Why included: Lineup efficiency modeled from clustered player tendencies and a new positional framework; NBA lineup/net-rating modeling.

### 32. A Poisson Betting Model with a Kelly Criterion Element for European Soccer
- File: `shah-2021-poisson-betting-model-kelly-soccer.pdf`
- Authors: Kushal Shah, James Hyman, Dominic Samangy (full author list from the paper itself; the Sloan page lists only the first author)
- Year: 2021
- Pages: 16
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080665_KushalShah-PoissonBetting-RPpaper.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/a-poisson-betting-model-with-a-kelly-criterion-element-for-european-soccer
- Why included: Named paper #6: Poisson scoring model for soccer betting with a Kelly criterion staking element; the canonical model-plus-sizing template.

### 33. Baseball Predictions and Strategies Using Explainable AI
- File: `silver-2021-baseball-predictions-explainable-ai.pdf`
- Authors: Joshua Silver, Singlearity
- Year: 2021
- Pages: 20
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2208066c_JoshSilver-BaseballAI-RPpaper.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/baseball-predictions-and-strategies-using-explainable-ai
- Why included: MLB prediction with explainable AI; feature attribution practice relevant to model governance and trust.

### 34. MAYFIELD: Machine Learning Algorithm for Yearly Forecasting Indicators and Estimation of Long-Run Player Development
- File: `williams-2021-mayfield-nfl-player-forecasting.pdf`
- Authors: Alexander Williams, The Ohio State University
- Year: 2021
- Pages: 27
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2208065e_AlexWilliams-Mayfield-RPpaper.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/mayfield-machine-learning-algorithm-for-yearly-forecasting-indicators-and-estimation-of-long-run-player-development
- Why included: MAYFIELD: machine-learning yearly forecasting of NFL player statistics (kNN/LSH); season-long player projection method.

### 35. Using Machine Learning to Describe how Players Impact the Game in the MLB
- File: `heaton-2022-ml-player-impact-mlb.pdf`
- Authors: Connor Heaton, Prasenjit Mitra
- Year: 2022
- Pages: 22
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220806df_Using%20Machine%20Learning%20to%20Describe%20How%20Players%20Impact%20the%20Game%20in%20the%20MLB%202.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/using-machine-learning-to-describe-how-players-impact-the-game-in-the-mlb
- Why included: Machine-learning description of how MLB players impact games; impact measurement transferable to player props.

### 36. A Game-theoretic Approach to the Football Endgame: When Should the "2-Minute Drill" Begin?
- File: `mcguire-2022-football-endgame-game-theory.pdf`
- Authors: Logan McGuire, Franklin Kenter
- Year: 2022
- Pages: 29
- Source: Sloan paper page links a DOCX (no PDF); converted to PDF with LibreOffice
- Sloan page: https://www.sloansportsconference.com/research-papers/a-game-theoretic-approach-to-the-football-endgame-when-should-the-2-minute-drill-begin
- Why included: Game-theoretic football endgame decisions using win-probability payoff matrices built from play-by-play data; in-game win probability.

### 37. Estimating Positional Plus-Minus in the NBA
- File: `gong-2023-positional-plus-minus-nba.pdf`
- Authors: Hua Gong, Su Chen
- Year: 2023
- Pages: 19
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080796_Estimating%20Positional%20Plus-Minus%20in%20the%20NBA.docx.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/estimating-positional-plus-minus-in-the-nba
- Why included: Position-aware plus-minus estimation in the NBA; a refinement of the RAPM line for player impact.

### 38. Learning Contextual Event Embeddings to Predict Player Performance in the MLB
- File: `heaton-2023-contextual-event-embeddings-mlb.pdf`
- Authors: Connor Heaton, Prasenjit Mitra,
- Year: 2023
- Pages: 14
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080792_Learning%20Contextual%20Event%20Embeddings%20to%20Predict%20Player%20Performance%20in%20the%20MLB.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/learning-contextual-event-embeddings-to-predict-player-performance-in-the-mlb
- Why included: Contextual event embeddings to predict MLB player performance; sequence representation for player props.

### 39. Player Tracking Facilitates Valid Causal Inference: The Average Treatment Effect of Defender Proximity on Scoring
- File: `tenan-2023-causal-inference-defender-proximity.pdf`
- Authors: Matthew S. Tenan, Ali R. Rezai
- Year: 2023
- Pages: 11
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc22080798_Player%20Tracking%20Facilitates%20Valid%20Causal%20Inference%20-%20The%20Average%20Treatment%20Effect.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/player-tracking-facilitates-valid-causal-inference-the-average-treatment-effect-of-defender-proximity-on-scoring
- Why included: Causal estimate (ATE) of defender proximity on scoring from tracking data; causal adjustment methods for prop features.

### 40. The Strain of Success: A Predictive Model for Injury Risk Mitigation and Team Success in Soccer
- File: `everett-2024-strain-of-success-injury-risk.pdf`
- Authors: Gregory Everett, Dr. Ryan Beal, Dr. Tim Matthews, Prof. Sarvapali Ramchurn, Prof. Timothy Norman
- Year: 2024
- Pages: 19
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2208081c_The%20Strain%20of%20Success%20-%20A%20Predictive%20Model%20for%20Injury%20Risk%20Mitigation%20and%20Team%20Success%20in%20Soccer.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/the-strain-of-success-a-predictive-model-for-injury-risk-mitigation-and-team-success-in-soccer
- Why included: Predictive injury-risk model (soccer); the method transfers to availability-risk modeling in beezy leagues.

### 41. Doinkalytics: A New Paradigm in National Football League (NFL) Placekicking Evaluation
- File: `dube-2025-doinkalytics-nfl-placekicking.pdf`
- Authors: Dube, Lorenzo; Queralt, Samuel; Fink, Joshua; Goldsberry, Kirk; Bushong, Vanna
- Year: 2025
- Pages: 16
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220808ee_Doinkalytics.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/doinkalytics-a-new-paradigm-in-national-football-league-nfl-placekicking-evaluation
- Why included: Difficulty-adjusted NFL placekicking evaluation including weather and elevation; kicker performance context.

### 42. Transformer-Based Baseball Modeling for Pitch Outcome Prediction and Strategy Optimization
- File: `kneita-2025-transformer-pitch-outcome-prediction.pdf`
- Authors: Kneita, Declan
- Year: 2025
- Pages: 23
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220808eb_Transformer-Based%20Baseball%20Modeling%20for%20Pitch%20Outcome%20Prediction%20and%20Strategy%20Optimization.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/transformer-based-baseball-modeling-for-pitch-outcome-prediction-and-strategy-optimization
- Why included: Transformer model for pitch outcome prediction; sequence modeling for pitch-level MLB markets.

### 43. Enhancing NBA True Shot Charts: A Probabilistic Spatial Approach to Rebounding and Possession Value
- File: `stephanos-2025-nba-true-shot-charts-possession-value.pdf`
- Authors: Stephanos, Dembe
- Year: 2025
- Pages: 11
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc220808ed_Enhancing%20NBA%20True%20Shot%20Charts.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/enhancing-nba-true-shot-charts-a-probabilistic-spatial-approach-to-rebounding-and-possession-value
- Why included: Probabilistic spatial model of rebounding and possession value in the NBA; possession-value modeling.

### 44. Deep Reinforcement Learning for NBA Player Valuation: A Temporal Difference Approach with Shapley Attribution
- File: `jenkins-2026-deep-rl-nba-player-valuation.pdf`
- Authors: Ben Jenkins
- Year: 2026
- Pages: 28
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/699f0fc784ddace11b3f824f_Final%20NBA%20DRL%20Sloan%20Paper.docx.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/deep-reinforcement-learning-for-nba-player-valuation-a-temporal-difference-approach-with-shapley-attribution
- Why included: Deep reinforcement learning for NBA player valuation with Shapley attribution; impact metric plus attribution method.

### 45. Tackling Causality: Estimating Frame-Level Defensive Impact with Multi-Agent Transformers
- File: `jenkins-2026-tackling-causality-defensive-impact.pdf`
- Authors: Ben Jenkins
- Year: 2026
- Pages: 24
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/699f0f3c56c730735edf2278_Tackling%20Causality%20Final%20Sloan.docx.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/tackling-causality-estimating-frame-level-defensive-impact-with-multi-agent-transformers
- Why included: Frame-level NFL defensive impact with multi-agent transformers and a causal framing; defensive context features.

### 46. HoopEval: Individual Player Action Evaluation via Deep Reinforcement Learning
- File: `wang-2026-hoopeval-player-action-evaluation.pdf`
- Authors: Xing Wang, Yu Fu, Sheng Xu, Konstantinos Pelechrinis, Mingxin Zhang, Miguel Ángel Gómez Ruano, Guiliang Liu, Shaoliang Zhang
- Year: 2026
- Pages: 13
- Source: https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/699f0e63ed0f8d317b3d0a0c_HoopEval_%20Individual%20Player%20Action%20Evaluation%20via%20Deep%20Reinforcement%20Learning.pdf
- Sloan page: https://www.sloansportsconference.com/research-papers/hoopeval-individual-player-action-evaluation-via-deep-reinforcement-learning
- Why included: HoopEval: deep RL evaluation of individual player actions in the NBA; play-level value features for props.

## Not obtained

### Jens (Jeremias) Engelmann, "Possession-Based Player Performance Analysis in Basketball (Adjusted +/- and Related Concepts)" (named paper #2)
Not a Sloan conference paper on the evidence available: bibliographic records show it as a 2017 chapter (pp. 215-228) in Handbook of Statistical Methods and Analyses in Sports (Chapman & Hall/CRC), and it does not appear in the Sloan archive. (PIPM, the metric the request associated with it, was built by Jacob Goldstein in 2018 on a 15-year RAPM sample provided by Engelmann.) The chapter is paywalled. Tried: publisher preview PDF (front matter and contents only, chapter body not included), multiple web searches for an author or institutional copy, OpenAlex, Semantic Scholar (rate-limited), and the Wayback Machine CDX index of the old Sloan uploads. No legitimate full text was found, so nothing was substituted.

### Franks et al., "Counterpoints" Sloan PDF (named paper #3)
The Sloan-posted Counterpoints PDF itself could not be located on the current Sloan site or any mirror. The file included here is the same authors' published journal version of that defensive-metrics work (Annals of Applied Statistics 2015); see entry 15 in the list above. The substitution is stated openly in that entry.

## Notable near-misses (screened out, for audit)

- Flipping Coins in the War Room (2011): NFL draft predictability; draft papers excluded by the criteria.
- Live by the Three, Die by the Three? (2013): Standings-incentive risk strategy, not a forecasting or market model.
- To Crash or Not To Crash (2013): In-game offensive-rebounding tactic tradeoff; no predictive model.
- What Does It Take to Call a Strike? (2014); Who Is Responsible for a Called Strike? (2015): Umpire/catcher framing attribution; no predictive or market model.
- Quality vs Quantity (2015, soccer): Shot-quality (xG-style) method is kin to NHL shot-quality work, but the paper is soccer-scoped and beezy has no soccer market.
- A Switching Dynamic GLM to Detect Abnormal Performances in MLB (2017): Performance-enhancement/integrity detection, not forecasting.
- A Data Driven Goalkeeper Evaluation Framework (2019, soccer): Method kin to DIGR/THoR, but soccer goalkeepers; excluded on league scope.
- DeepQB (2019): Quarterback decision quality with no outcome or prediction head.
- Changing the Major League Baseball (2020): Descriptive investigation of the ball; no model.
- Pulling Starters (2020): Starting-pitcher hook-decision evaluation; the predictive angle is covered by the 2014 in-game MLB paper included above.
- Player Benchmarking and Outcomes (2020): Behavioral feedback science; no betting or forecasting model.
- Sharpstack (2021): DFS lineup correlation optimizer; fantasy-roster work is excluded even though the correlation thinking is SGP-adjacent.
- Increasing the Shot at a Quality Draft Decision (2021): Bayesian shrinkage method transfers, but the object is draft prospects; draft excluded.
- Performance Index (2021): Esports; out of scope.
- Correcting for Preferential Bias in NFL Fourth-Down Decision Making (2023): Decision-data bias correction, not forecasting.
- How Much Do Faceoffs Matter? (2024): Too narrow; no prop or market surface.
- No More Throwing Darts at the Wall (2024): Fair handicaps via Markov decision processes, but the sport is darts.
- Causal Impact of Offensive Linemen on Pass Plays (2025): No prop or market surface.
- An Extensive Investigation of Strategies in Baseball (2025): Extensive-form game solving, not forecasting.
- How Much Do Coaches Matter (year varies by listing): Coach/leader effects; a front-office question, not a market model.
- The Economic Impact of NBA Superstars (ticketing paper): Ticketing/business; excluded. The Sloan archive also lists this work twice under two pages.
