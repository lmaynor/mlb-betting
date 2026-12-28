# INVENTORY: MOD-39 comb (NBA game-lines OT mixture)

Combed 2026-12-27 by a Sonnet worker through the shared throttled read-only GitHub helper. Nothing cloned, nothing run, no owner contacted. Stars, license and last-push values are the GitHub search/API fields as returned.

## Query record

Repo searches (14 of 14 budget):

1. nba totals brier  (0 results)
2. nba spread log loss  (0 results)
3. nba margin distribution  (1 result)
4. nba overtime model  (0 results)
5. nba total points distribution  (0 results)
6. nba game probability calibration  (3 results)
7. nba walk-forward spread  (5 results)
8. nba win probability brier  (2 results)
9. nba totals model  (20 results)
10. nba spread model  (20 results)
11. nba over under prediction  (20 results)
12. nba score distribution  (13 results)
13. nba point spread brier  (0 results)
14. nba game prediction calibration  (3 results)

Code searches (3 of 4 budget):

1. overtime tie-mass nba  (7 hits; useful: andrewkemmer/sports_prediction_model gaussian_family.py; also returned the owner's own repo lmaynor/mlb-betting, ignored)
2. regulation margin overtime nba  (noise: vocabulary/wordlist files; one NFL-NBA-Predictor nba.py hit, not inspected)
3. nba spread calibration closing line  (noise: wordlists and READMEs; one docs/nba/data.md hit in SamBamCH/ivan, not inspected)

Observation on the surface: the AND-semantics of repo search returned zero for every metric-term query (brier, log loss, distribution, overtime) and the code search is dominated by wordlist noise, so the public field is findable only through domain-term sweeps (totals/spread/over under) and the walk-forward qualifier. Public NBA game-line repos almost never report Brier or log loss against the close; the few that do are listed as IN DEPTH.

Files read in depth (via the helper): README of Syrreall/nba-model (plus reports/phase3_vs_closing_line.csv and file tree), sean-qin-usa/nba-prediction-model (README, docs/OVERVIEW.md, docs/LIMITATIONS.md, file tree), eookodik/NBA-Scoring-Model (README), andrewkemmer/sports_prediction_model (nba-backend/backend/gaussian_family.py, first 9,000 chars), LineSight, ShamgarBN/nba-bet-engine, Swish, 8bitGuitar/nba-over-under, zuyio/nba-model (READMEs).

## Every repo seen (79 distinct from repo search, plus the code-search repos listed below the table)

Verdict column: IN DEPTH means metadata, README evaluation text and at least a tree or named file. "Seen, not inspected" means only the search-result description was read.

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---:|---|---|---|---|
| jensenbenjamin/NBA_Betting_Model | 27 | none | 2022-03-29 | README only. Reject | 27 stars, 10 KB, README is two lines, last push 2022. Nothing to grade. |
| andrewderango/NHL-Game-Probabilities | 14 | MIT | 2025-04-12 | README fetched. Reject for this row | MIT; NHL-first ML classifier; no NBA OT/distribution content evaluated. |
| abzdel/NBA_Over_Under_Prediction_App | 9 | CC0-1.0 | 2022-12-14 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| nihalafs11/StatsPicksNBA | 8 | none | 2024-07-17 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ZachLiu519/nba-model | 3 | none | 2021-06-09 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| julesguasp/NBA_Spread_Model | 3 | none | 2021-11-04 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| xpoes123/nba-modeling | 2 | none | 2026-12-08 | README intro only. Reject for this row | Player RAPM+Elo rating engine for spread; player-level, no OT or distribution content seen. |
| JManson2038/NBA_AI_agent_Game_Predictor | 1 | MIT | 2026-11-20 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| mroditall2x/NBA-Model- | 1 | none | 2026-12-28 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| zuyio/nba-model | 1 | none | 2026-03-01 | IN DEPTH. Reject | Line is a model input (residual on market), tier accuracy claims (57.3%, 68.4% at >=5pt) are flattering; no CIs read. No license. |
| oschultz47/NBAModel | 1 | none | 2024-11-08 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| barbozajerry/NBA | 1 | none | 2022-04-29 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ericmpeter/NBAPredictionModel | 1 | none | 2023-01-12 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| bernardokoen/NBAPredictiveBettingModel | 1 | none | 2020-12-14 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| thejas-suvarna/NBA-Betting-Model | 1 | none | 2020-05-09 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| sean-qin-usa/nba-prediction-model | 1 | none | 2026-12-28 | IN DEPTH. Pass as model; process borrow | Best-documented repo found. Market-blind model trails close; the winning variant starts from the opener (market input, doctrine-incompatible). Hash-sealed prereg files, honest limitations. No license. |
| markus-proesch/Point-Spread-NBA | 1 | none | 2020-05-08 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| SakethSripada/NBA-OverUnder-Prediction | 1 | MIT | 2024-07-12 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| leowei08/NBAScoresPrediction | 1 | none | 2021-10-07 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| SidSub1041/NBA-Player-Prop-Model | 1 | none | 2026-12-28 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| attit-maharjan/NBA_Total_prediction | 1 | none | 2026-02-26 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ricardozacarias/nba-timeouts | 1 | none | 2026-08-06 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| vaidsaransh/NBA-Performance-Analysis-Regular-v-s-Playoff-Season | 1 | none | 2023-05-23 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| GalacticAvenger/nba-prediction-market-thesis | 1 | MIT | 2026-12-23 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| jason-wes/nba-game-simulator | 0 | MIT | 2023-05-03 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| danielduongg/nba-game-predictor | 0 | none | 2026-06-18 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| AnzaAbbasi/Sports-Betting-Model | 0 | MIT | 2026-06-29 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Syrreall/nba-model | 0 | none | 2026-12-10 | IN DEPTH. Pass | Walk-forward win prob/spread/total, honest: its own ridge loses to the close (margin MAE 10.79 vs 10.36; total 15.13 vs 14.36). Phase 4 blends with market (anchor weights); no OT treatment seen. No license. |
| kushaltrivedi31/LineSight | 0 | none | 2026-08-31 | IN DEPTH. Pass | Season walk-forward, leakage tests, no real closing lines (synthetic markets only). Single Gaussian residual sigma, same shape as T1. No license. |
| karllennon/NBA-Outcome-Predictor | 0 | none | 2026-10-25 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ShamgarBN/nba-bet-engine | 0 | MIT | 2026-06-23 | IN DEPTH. Pass | Walk-forward 11,492 games, Brier 0.225 ML; headline is conviction-tier hit rates (selection on the graded set), no market LL comparison in the README. MIT. |
| bigboybigbet/Swish | 0 | none | 2026-11-09 | IN DEPTH. Pass; confirms discipline | Kalman-Elo, 7 held-out seasons, paired SE reported, null variants published; correlated MC for totals, no OT term. Odds used only for edge/Kelly (claim). No license. |
| dakshtiwari-max/nba-win-probability | 0 | none | 2026-12-20 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| dannylenney/nba-win-probability | 0 | none | 2026-07-24 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| michaelcgurka/nba-model | 0 | none | 2026-02-05 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| sgunzberg-sys/NBA-Model-Dashboard | 0 | none | 2026-12-27 | README only. Reject | One-line README, no evaluation content. |
| nfrancois1/NBA-Model | 0 | none | 2025-05-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| jwoodson2014/NBA-O-U-Betting-Model | 0 | none | 2022-01-22 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| drewjunk057/nba-model | 0 | none | 2026-11-30 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| SNK2002/nba-bayes | 0 | none | 2026-05-11 | Tree only. Reject | Single index.html; no README. |
| raucci12/linear-regress-NBA-outcome-model | 0 | none | 2024-11-19 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| jakebode/nba-win-totals-25-26 | 0 | none | 2025-10-03 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| eookodik/NBA-Scoring-Model | 0 | none | 2026-12-27 | IN DEPTH. Idea borrow (OT term) | Explicit OT handling (pace normalized to 48 min, expected OT scoring added to team scores). 262 graded games, descriptive only, no license. |
| theodorictran/NBA_OVER_UNDER_TOTAL | 0 | none | 2025-10-08 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| VeroUpad/NBA-Playoffs-Predictive-Modeling | 0 | none | 2025-03-07 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Benstant024/nba-prediction-model | 0 | none | 2025-10-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Engy-22/NBAPointSpread | 0 | none | 2019-05-10 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| jisantuc/NBAPrediction | 0 | MIT | 2017-01-28 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| masonboyles/modeling_NBA_spreads | 0 | none | 2024-12-17 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| haydenmyers48/NBAModel | 0 | none | 2022-09-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| OwenTat7/NBA_Spread_Prediction_Model | 0 | none | 2025-12-05 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ellbosch/light-years | 0 | none | 2017-11-02 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| cooperwidmayer1-netizen/NBA-Prediction-Model | 0 | none | 2026-03-19 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| MichaelDeng03/over_under | 0 | none | 2023-07-18 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| tigerzhang153/bookie | 0 | none | 2025-11-22 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Monikapm19/nba-over-under | 0 | none | 2026-10-06 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| linsdell/nba-over-under-prediction | 0 | none | 2020-04-10 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| 8bitGuitar/nba-over-under | 0 | none | 2026-10-12 | IN DEPTH. Pass; corroborates | Market-free totals model loses to the line (MSE 347.7 vs 320.4); with the line as input only ties; AUC 0.49-0.52; honest CIs. Student project. No license. |
| geloganu/NBA_Over_Under_Models | 0 | MIT | 2023-07-25 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| logan-ge/NBA_Over_Under_Models | 0 | MIT | 2026-12-19 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| currymaster80/NBA-Over-Under | 0 | none | 2026-11-24 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| 1ByteAtATime/NBA_Prediction_Beating_the_Over_Under_Total | 0 | none | 2020-06-01 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ApexAryan/proedge | 0 | none | 2026-09-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| drewhibbard/NBA-Game-Predictions | 0 | none | 2020-06-22 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ceddto100/NBAo-upredict-model | 0 | none | 2024-11-27 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Ayaan06/MLPicks | 0 | none | 2025-11-19 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| krishbali03/nbaStatPredictor | 0 | Apache-2.0 | 2025-11-29 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Exploratory-Data-Analysis/NBA-Scores | 0 | none | 2022-04-20 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| AlexSkerv/NBA-Player-Scoring-Distribution | 0 | none | 2025-09-28 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| Nspiroff/nba-calibrated-forecasting | 0 | MIT | 2026-06-05 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| y6ctq4cyny-ops/NBA-player-score-prediction | 0 | none | 2025-11-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| mateja5rov/NBA-player-score-prediction | 0 | none | 2025-11-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| ryansalsbury1/NBA-Game-Recap-Report | 0 | none | 2025-05-15 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| HarryCennnn/NBA_Visualization | 0 | none | 2025-12-12 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| h-bohidar/NBA-Stat-Engine | 0 | MIT | 2026-10-13 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| evanmanolis/NBA_Scoring_Poisson | 0 | none | 2026-05-29 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| andrewzheng30/NBA-Data-Analysis | 0 | none | 2025-01-13 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |
| MwangangiBrian/court-side-notifications | 0 | none | 2025-01-10 | Seen, not inspected | Search-result description only; does not indicate OT/distribution work or a graded-versus-close evaluation. |

Code-search-only repo inspected in depth: andrewkemmer/sports_prediction_model (0 stars, no license, last push 2026-12-19, 3.5 GB repo): IN DEPTH. Idea borrow (shape). Split-skew Gaussian + integer-lattice correction with causal OOF refit, via nba-backend/backend/gaussian_family.py; its own comment notes NBA OT does not preserve the parity flip; README not read.

Code-search-only repos (not inspected): CoderQuan2/betmodel-v5 (pricing_insights.py), asgoodman224/NFL-NBA-Predictor (nba.py), SamBamCH/ivan (docs/nba/data.md), magicjordan33/sports-betting-claude (README). The remaining code hits were unrelated wordlist files.
