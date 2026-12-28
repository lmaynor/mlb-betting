# Comb inventory, MOD-63 (mlb-home-runs-thick), 2026-12-27

Companion to REPORT.md. Read-only public inspection through the shared throttled cached helper (comb_gh.py); no clone, no code run, no owner contacted. Star, license and last-push values are as returned by GitHub search/repo metadata on the day. Two repos report a last push of 2026-12-28, one day after the comb date (clock or timezone difference in the API; recorded as returned).

## Query record

| # | surface | query | results returned |
|---|---|---|---|
| 1 | repo search | home run prediction | 20 |
| 2 | repo search | mlb home run model | 20 |
| 3 | repo search | mlb hr prop model | 2 |
| 4 | repo search | home run probability brier | 0 |
| 5 | repo search | home run log loss | 2 |
| 6 | repo search | home run calibration | 4 |
| 7 | repo search | mlb hr walk-forward | 0 |
| 8 | repo search | batter home run probability | 2 |
| 9 | repo search | mlb statcast barrel hr | 1 |
| 10 | repo search | hr prop clv | 1 |
| 11 | repo search | mlb poisson binomial | 1 |
| 12 | repo search | mlb home run xgboost | 1 |
| 13 | code search | home run brier_score_loss mlb | 20 |
| 14 | code search | launch_speed_angle home_run calibration | 19 |
| 15 | code search | hr_yn mlb walk forward | 9 |
| 16 | code search | anytime home run log_loss | 20 |

Budget used: 12 of 14 repo searches, 4 of 4 code searches. Queries 5 ("home run log loss") and 4 ("home run probability brier") returned nothing relevant (the first returned only two unrelated notebook repos; the second returned none). "mlb hr walk-forward" returned none. The league qualifier (mlb) and the short form (hr) are what separate the field from soccer and other uses of "home run" as a metaphor. Metric-term repo search was nearly barren; code search on brier_score_loss and launch_speed_angle surfaced the real HR evaluators (sports-edge) that repo search had missed, consistent with the SKILL field note.

## Repos seen (search surface)

| repo | stars | license | last push | verdict |
|---|---|---|---|---|
| B9kBets/HomeRun-predictions- | 0 | MIT | 2026-09-04 | INSPECTED. Scaffold (ApexHR). README says only config, contracts, leakage validation, Monte Carlo primitives, tests and CI exist; training, calibration, backtest not yet built. Architecture mirrors MOD-63 (per-PA p, PA-count distribution, frozen ledger). No results to grade. Borrow: ledger and feature_cutoff_ts leakage-test pattern (reimplement). |
| christianbmay23/mlb-hr-predict | 0 | none | 2025-07-29 | INSPECTED (README + tree). Production-app scaffolding (Next.js, FastAPI, Feast, MLflow). Tree holds many committed prediction files named realistic/simple_fixed/verified plus TRUSTWORTHINESS and TRANSPARENCY reports, which suggests hand-tuned output scaling (inference from file names; no code read). No license. Reject. |
| dmboynton56/sports-edge | 0 | none | 2026-12-28 | INSPECTED (README, evaluate_mlb_home_run_predictions.py, backtest_mlb_home_runs.py, train_mlb_home_run_model.py head). Multi-sport portfolio app. HR: RandomForest on time-split, features built chronologically from prior box scores, evaluator reports Brier, log loss, AUC, top-10 hit rate on saved pre-game rows. No market comparison seen. No license. Honest metric set, thin baseline. Pass; process idea (freeze row, join box-score outcome) already ours. |
| gstoke8/mlb-props | 0 | none | 2026-07-05 | INSPECTED (README + tree). HR logistic regression, Platt calibration, walk-forward hr_backtest.py, CLV tracking. Blends model output with market implied probability 70/30 and sizes Kelly: doctrine-incompatible as a model. Committed .pkl model binaries. No license. Process note only (CLV capture design). |
| reelkixmedia/prosync-mlb-analytics | 0 | none | 2026-11-16 | INSPECTED. Nightly board + self-grading loop; docs/HR-RESEARCH-AUDIT.md is a literature compilation worth reading as claims; FINDINGS.md grades by slip hit rates (flattering metric). Uses the-odds-api game totals as a feature (market-derived input, doctrine flag). Composite hand-weighted score. No license. Borrow ideas only: spray angle, carry environment, log5 warning, stabilization constants. |
| Sam-Gartenstein/home-run-prediction | 1 | none | 2026-02-08 | INSPECTED. Bayesian hierarchical per-PA HR (batter, pitcher, park; PyMC). README is two paragraphs plus Coming Soon; no evaluation, no license. Same layer structure as MOD-63, nothing graded. Pass. |
| SJTreadway/mlb_py | 0 | MIT | 2026-08-17 | INSPECTED (README + tree). XGBoost HR classifier, isotonic calibration, 290k batter-game rows 2020-2025, 5-fold TimeSeriesSplit AUC 0.620 (claim). README admits actual HR rate is 2x predicted at high confidence and calls it conservative by design (that is miscalibration); results shown are named winners. No market comparison. MIT. Pass; feature list is a cross-check only. |
| wizard-ron17/dong-tool | 1 | none | 2026-12-28 | INSPECTED (tree, research/mlb_hr_replay.py, research/mlb_hr_factors.py docstrings and loaders; README path returned 404). Closest process match found: fits P(HR) across EVERY starter-game, features from strictly earlier dates, shrunk to-date rates, walk-forward by month, factor scan with free-weight coefficient and paired t over games, top-fifth bucket check. Results not read. Its HR odds are priced from its own model (power, starter, slot, park); no market input seen in the files read. No license. Borrow process ideas (reimplement). |
| ajay04323/cpanel_CPSP | 13 | none | 2023-04-30 | Not inspected in depth (search description only: "Which of the following options best describes the role of Shared Hosting on a we"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| andrewmauro/statcastHR | 1 | none | 2018-11-10 | Not inspected in depth (search description only: "A model to predict the probability that a batter hits a home run in a given plat"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| arnoldokoye/hotbat | 0 | none | 2026-01-06 | Not inspected in depth (search description only: "ML Home-Run Prediction Model"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| axn2ai3/Dinger-Engine | 0 | none | 2026-04-07 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "Home Run Prediction" |
| Bacolts/2025-MLB-Home-Run-Prediction-Leaderboard | 0 | none | 2024-11-25 | Not inspected in depth (search description only: ""). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| Benk01/Bball_home_run_prediction_game | 0 | none | 2024-06-07 | Not inspected in depth (search description only: ""). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| camcaan/swc | 0 | none | 2019-05-09 | Not inspected in depth (search description only: "Software Carpentry logo Home Code of Conduct Setup Episodes  Extras  License Imp"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| CameronGelvezon/HomerunPrediction | 0 | none | 2025-10-06 | Not inspected in depth (search description only: "This project models the outcome of an AB and displays results for if the AB ende"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| chrisneagu/FTC-Skystone-Dark-Angels-Romania-2020 | 334 | none | 2024-04-12 | Not inspected in depth (search description only: "NOTICE This repository contains the public FTC SDK for the SKYSTONE (2019-2020) "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| craigkov101/HRChase | 0 | none | 2026-10-18 | Not inspected in depth (search description only: "App for home run predictions "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| DrBlackApple/RunnerInjuryPrediction | 0 | MIT | 2024-06-07 | Not inspected in depth (search description only: "This is a small project about predicting an injury of runners using a small neur"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| dyanpujols-pixel/dylantotitolindo | 0 | none | 2026-09-16 | Not inspected in depth (search description only: "Baseball script with prediction and home run features"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| dyanpujols-pixel/dylantotitolindo-script | 0 | none | 2026-09-16 | Not inspected in depth (search description only: "Baseball game GUI with prediction and home run features"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| EonSeungSeong/KBO-HomeRun-Prediction | 0 | none | 2024-12-15 | Not inspected in depth (search description only: "Analyzing and predicting home runs in 2024 using KBO hitter performance metrics "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| GraydonB43/Predicting-Home-Run-Outcomes-Using-Statcast-Data | 0 | none | 2025-02-28 | Not inspected in depth (search description only: "Implemented three different machine learning models in Python to predict home ru"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| isuleski/Predicting-MLB-Home-Runs | 0 | none | 2021-12-10 | Not inspected in depth (search description only: "Predicting home runs using a multivariate linear regression model in RStudio"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| joebochnik/MLB-Home-Run-Prediction-Masters-Thesis- | 1 | MIT | 2026-01-07 | Not inspected in depth (search description only: ""). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| JoshD28/mlb-hr-rates | 0 | none | 2025-12-31 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "Bayesian hierarchical modeling of MLB 2025 home run rates (H" |
| JoshuaDHaber/MLB-Prop-Predictor | 0 | none | 2026-10-02 | Not inspected in depth (search description only: "Daily MLB home run and strikeout projections from models built from scratch (log"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| justin-r-wong/MLB-Home_Run-Predictions-Project | 0 | none | 2024-02-20 | Not inspected in depth (search description only: ""). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| kutzjc/MLB-Outlier-Season-Study | 0 | none | 2026-07-31 | Not inspected in depth (search description only: "This was a personal project done that was performed by analyzing historical MLB "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| kyleemore25-max/mlb-hr-hub | 0 | Apache-2.0 | 2026-08-14 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "home run prediction model " |
| lcswnn/MLB-Home-Run-Projections-Using-Linear-Regression | 1 | MIT | 2024-02-01 | Not inspected in depth (search description only: "This repository contains a MLB Home Run Projection model that takes advantage of"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| ljansveld/mlb-pitcher-model | 0 | none | 2026-08-25 | Not inspected in depth (search description only: "Beta-Binomial outcome model for MLB starting pitchers, decomposed into a per-pla"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| luklov/HomeRuns | 1 | none | 2024-11-25 | Not inspected in depth (search description only: "Codebase for my IB Mathematics IA, a mathematical model that predicts MLB home r"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| maverick17036/mlb-hr-prop-model | 0 | none | 2025-05-09 | Not inspected (no description, stale 2025-05). Skipped for budget. |
| meganclapinski25/mlb-hr-prediction | 1 | none | 2025-05-29 | Not inspected in depth (search description only: "A machine learning project using linear regression to predict MLB home run outco"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| Mick13/-Home-Run-Predictions_Mickey-Shamah | 0 | MIT | 2023-05-23 | Not inspected in depth (search description only: ""). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| nananmorgan/mlb-tatis-hr-drought-analysis | 0 | none | 2026-05-26 | Not inspected in depth (search description only: "Cox Proportional Hazards modeling of MLB home run drought duration using Statcas"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| nathanabernhardt/MLB-Home-Runs-Predictive-Analytics | 0 | none | 2026-10-12 | Not inspected in depth (search description only: "Machine learning project featuring Ridge and Random Forest Regression models to "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| nickpollastro17/Automated-MLB-home-run-prediction-model-using-Statcast-data | 0 | none | 2026-07-16 | Not inspected in depth (search description only: "This is a fully-automated, daily-running home run projection model with a weight"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| PeiTzuHuang/MLB-HomeRun-Distance-Prediction | 0 | none | 2026-08-30 | Not inspected in depth (search description only: "A baseball data science project analyzing MLB Statcast data and predicting home "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| smohanty92/HomeRun-predictions | 0 | none | 2019-03-14 | Not inspected in depth (search description only: "Predicting the amount of HomeRuns an MLB player will hit in a season using Regre"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| SSpeterson2b/launchpoint-hr | 0 | none | 2026-12-07 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "LaunchPoint HR - Daily MLB Home Run Prediction Dashboard" |
| TannerHungerford/2026-mlb-home-run-projection-model | 1 | none | 2026-03-15 | Not inspected in depth (search description only: "Machine learning model projecting the 2026 MLB home run leaderboard using FanGra"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| TimduelStats/MLB-HomeRun-Predictor | 0 | none | 2024-09-28 | Not inspected in depth (search description only: "MLB-HomeRun-Predictor uses an XGBoost machine learning model to predict MLB home"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| Tunafisher77/mlb-model | 0 | none | 2026-10-30 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "Daily MLB Home Run Prediction Model" |
| vermadev54/NLP | 0 | none | 2019-03-28 | Not inspected in depth (search description only: "{  "cells": [   {    "cell_type": "markdown",    "metadata": {},    "source": [ "). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |
| yella937/mlb-home-run-model | 0 | none | 2026-07-25 | Not inspected in depth (budget; daily-dashboard or description-only hit, no evaluation vocabulary in the description). Candidate for a later sweep. Description: "" |
| zlandry11/Home-Run-Predictions | 0 | none | 2024-12-09 | Not inspected in depth (search description only: "Predicting MLB home run totals using statistical modeling and machine learning"). Not a graded model; name/description indicates a hobby or season-total or distance project, or a stale repo. |

## Code-search hits

| query | repo | path | note |
|---|---|---|---|
| home run brier_score_loss mlb | dmboynton56/sports-edge | data-core/scripts/train_mlb_home_run_model.py | inspected, see above |
| home run brier_score_loss mlb | dmboynton56/sports-edge | data-core/scripts/evaluate_mlb_home_run_predictions.py | inspected, see above |
| home run brier_score_loss mlb | dmboynton56/sports-edge | data-core/scripts/backtest_mlb_home_runs.py | inspected, see above |
| home run brier_score_loss mlb | dmboynton56/sports-edge | data-core/scripts/train_mlb_home_run_torch_model.py | inspected, see above |
| home run brier_score_loss mlb | gigadon/Thats-Baseball | src/mlb/models/backtest.py | not inspected (budget) |
| home run brier_score_loss mlb | lmaynor/mlb-betting | mlb/training/calibrate_f5_v5.py | our own repo (ignore) |
| home run brier_score_loss mlb | lmaynor/mlb-betting | mlb/training/retrain_f5_v5.py | our own repo (ignore) |
| home run brier_score_loss mlb | lmaynor/mlb-betting | mlb/training/retrain_hr_v6.py | our own repo (ignore) |
| home run brier_score_loss mlb | lmaynor/mlb-betting | mlb/training/calibrate_nrfi_v18.py | our own repo (ignore) |
| home run brier_score_loss mlb | lmaynor/mlb-betting | mlb/training/retrain_nrfi_v18.py | our own repo (ignore) |
| home run brier_score_loss mlb | dmboynton56/sports-edge | data-core/src/models/mlb_runline_model.py | inspected, see above |
| home run brier_score_loss mlb | Volodymyr4K/market-efficiency-lab | sports/mlb/scripts/backtest_run_line.py | not inspected (budget) |
| home run brier_score_loss mlb | ChrisDHayes/blue-jays-anatomy-of-an-almost | research/phase9/phase9_win_probability.py | not inspected (budget) |
| home run brier_score_loss mlb | jossoficial/Major-leaguebaseball | src/backtest/backtester.py | not inspected (budget) |
| home run brier_score_loss mlb | GaboLarrazabal13/MLB-GAME-PREDICTOR | src/mlb_training.py | not inspected (budget) |
| home run brier_score_loss mlb | dguillot-gh/Sports-Betting-Analyzer | backend/scripts/mlb_spread_model.py | not inspected (budget) |
| home run brier_score_loss mlb | lucasbhatia/SlipEdge | services/quant/app/services/models/mlb_model.py | not inspected (budget) |
| home run brier_score_loss mlb | amoore3234/sports-data-api | ml_model/mlb_regressor_model.py | not inspected (budget) |
| home run brier_score_loss mlb | Vc9002/model-prediction | scripts/train_mlb_nrfi_v4.py | not inspected (budget) |
| home run brier_score_loss mlb | William-Metz/sportssim | ml/train_mlb.py | not inspected (budget) |
| launch_speed_angle home_run calibration | justinloo12/weight-room-hero-sim | dashboard.py | not inspected (budget) |
| launch_speed_angle home_run calibration | iamjpescobar/honestygfymodel | precompute.py | not inspected (budget) |
| launch_speed_angle home_run calibration | johnmsimo/mlb-analytics-hub | regenerate_models.py | not inspected (budget) |
| launch_speed_angle home_run calibration | cbwinslow/mlbr | site/data_dictionary.qmd | not inspected (budget) |
| launch_speed_angle home_run calibration | JohnHuntV/mlb-game-predictor | src/pa_outcome_pipeline.py | not inspected (budget) |
| launch_speed_angle home_run calibration | captainslab/captains-prediction-companion | scripts/mlb/hr-engine/regular-game-model.mjs | not inspected (budget) |
| launch_speed_angle home_run calibration | chillpeter1010/petestation | docs/API_CONTRACTS.md | not inspected (budget) |
| launch_speed_angle home_run calibration | jmjohnson3/jmjohnson3 | MLB_SPORTSBETTING.py | not inspected (budget) |
| launch_speed_angle home_run calibration | pedrodgn/sports_analysis | MLB_model.ipynb | not inspected (budget) |
| launch_speed_angle home_run calibration | iamjpescobar/honestygfymodel | app/engines/statcast_engine.py | not inspected (budget) |
| launch_speed_angle home_run calibration | wizard-ron17/dong-tool | research/mlb_hr_factors.py | inspected, see above |
| launch_speed_angle home_run calibration | wizard-ron17/dong-tool | scripts/build-data.js | inspected, see above |
| launch_speed_angle home_run calibration | pablokunkel/mlb_bets_project | generate_picks.py | not inspected (budget) |
| launch_speed_angle home_run calibration | fcastaDataNerd/TCN_MLB | StuffTCN.ipynb | not inspected (budget) |
| launch_speed_angle home_run calibration | andrewkemmer/sports_prediction_model | mlb-backend/backend/features.py | not inspected (budget) |
| launch_speed_angle home_run calibration | lmaynor/mlb-betting | notebooks/HR_Pro_v6.ipynb | our own repo (ignore) |
| launch_speed_angle home_run calibration | osh2k21/MLB-Analysis | tests/test_core.py | not inspected (budget) |
| launch_speed_angle home_run calibration | pablokunkel/mlb_bets_project | tests/smoke.py | not inspected (budget) |
| launch_speed_angle home_run calibration | andrewkemmer/sports_prediction_model | mlb-backend/backend/test_run_engine_contract.py | not inspected (budget) |
| hr_yn mlb walk forward | lmaynor/mlb-betting | mlb/analysis/backtest_market.py | our own repo (ignore) |
| hr_yn mlb walk forward | lmaynor/mlb-betting | handoffs/handoff_2026-06-30_gen_preds_backtest_verdict.md | our own repo (ignore) |
| hr_yn mlb walk forward | lmaynor/mlb-betting | mlb/analysis/bettingpros_to_parquet.py | our own repo (ignore) |
| hr_yn mlb walk forward | Keyvaniath/bpleone-betting | python/alpha_pick_record.py | not inspected (budget) |
| hr_yn mlb walk forward | Keyvaniath/bpleone-betting | python/all_picks_tracker.py | not inspected (budget) |
| hr_yn mlb walk forward | lmaynor/mlb-betting | docs/designs/kalshi_auto_execution.md | our own repo (ignore) |
| hr_yn mlb walk forward | lmaynor/mlb-betting | docs/audits/2026-08-16_cloud_efficiency_and_profitability_review.md | our own repo (ignore) |
| hr_yn mlb walk forward | Keyvaniath/bpleone-betting | data/ledger_summary.json | not inspected (budget) |
| hr_yn mlb walk forward | Keyvaniath/bpleone-betting | .github/workflows/daily-pipeline.yml | not inspected (budget) |
| anytime home run log_loss | mlflow/mlflow | CHANGELOG.md | not inspected (budget) |
| anytime home run log_loss | NickAltstein/Propstein | src/td_backtest.py | not inspected (budget) |
| anytime home run log_loss | ryanpmcintire/nfl_py3 | docs/anytime_valid.md | not inspected (budget) |
| anytime home run log_loss | mopsha/betlab-portfolio | src/betlab/backtest_td.py | not inspected (budget) |
| anytime home run log_loss | thelabpicks/thelab | backend/engine/tuning.py | not inspected (budget) |
| anytime home run log_loss | mopsha/betlab-portfolio | src/betlab/backtest_props.py | not inspected (budget) |
| anytime home run log_loss | Mustafa-ibrar-prog/model-room | modeling/modelroom/nfl/props/backtest.py | not inspected (budget) |
| anytime home run log_loss | antwonetisdale10/matchpredict | matchpredict2/predictor/views.py | not inspected (budget) |
| anytime home run log_loss | supremedean/PBP-data | firsttd/players_backtest.py | not inspected (budget) |
| anytime home run log_loss | tjolmo/bardown-iq | backend/predictions/prediction_log.py | not inspected (budget) |
| anytime home run log_loss | Jopdevries/scorito_wk | scorito_wk_odds_optimizer/cli.py | not inspected (budget) |
| anytime home run log_loss | plutoskio/soccer_bot | src/soccer_bot/modeling/player_hierarchy.py | not inspected (budget) |
| anytime home run log_loss | AddversitY/coach | tools/accuracy_scorecard.py | not inspected (budget) |
| anytime home run log_loss | lmaynor/mlb-betting | beezy-ops/bakeoff-outputs/code/run_cells.py | our own repo (ignore) |
| anytime home run log_loss | ryanpmcintire/nfl_py3 | docs/closure_audit.md | not inspected (budget) |
| anytime home run log_loss | supremedean/PBP-data | firsttd/SCHEMA.md | not inspected (budget) |
| anytime home run log_loss | aldogioia/BetAgent | src/betagent/modeling/bundle.py | not inspected (budget) |
| anytime home run log_loss | Anik-AC/FootyForecast | web/lib/types.ts | not inspected (budget) |
| anytime home run log_loss | wlazlod/probcal | docs/scripts/build_notebook.py | not inspected (budget) |
| anytime home run log_loss | jeffbrokaw/brokaw-bets | PREDICTION-TRACKER-AUDIT.md | not inspected (budget) |

Code-search hits not inspected that look worth a later sweep for a Poisson-binomial / PA-level HR build: JohnHuntV/mlb-game-predictor (src/pa_outcome_pipeline.py), captainslab/captains-prediction-companion (scripts/mlb/hr-engine), iamjpescobar/honestygfymodel (app/engines/statcast_engine.py), Volodymyr4K/market-efficiency-lab, gigadon/Thats-Baseball. Listed only; no grade implied.
