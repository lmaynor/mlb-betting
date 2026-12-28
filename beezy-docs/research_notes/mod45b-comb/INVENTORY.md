# Inventory: MOD-45b comb (NFL anytime TD price-outlier rule), 2026-12-27

Every query run and every repo seen. Method: shared throttled cached read-only GitHub helper (search API, README, tree and named-file reads only; no clone, no star, no fork, no issue, no contact with any owner). Stars, license (API SPDX field; NOASSERTION or none = treat as default copyright, ideas only) and last push are as the API reported them on 2026-12-27 (UTC pushes can read 2026-12-28).

## Query record

### Repo searches (14 of 14 budget)

| # | Query | Hits |
|---|---|---|
| 1 | anytime touchdown model | 2 |
| 2 | anytime td brier | 0 |
| 3 | nfl touchdown scorer log loss | 0 |
| 4 | nfl player props calibration | 3 |
| 5 | nfl prop bets walk-forward | 0 |
| 6 | line shopping props | 5 |
| 7 | stale line detection sportsbook | 0 |
| 8 | nfl touchdown prediction | 14 |
| 9 | nfl anytime td | 9 |
| 10 | anytime td clv | 1 |
| 11 | nfl player props model | 20 |
| 12 | touchdown scorer poisson | 0 |
| 13 | closing line value props | 4 |
| 14 | cross-book median odds | 0 |

Notes: zero-hit queries (4 of the 5 metric-term crossings, plus the stale-line and cross-book phrasings) are real findings: the metric vocabulary and the shard's own vocabulary are rare in the public field. Hits for 'line shopping props' were mostly NBA or unrelated. Hits for 'closing line value props' were mostly noise (unrelated games or old repos); the only relevant hit was ThePulse (a football odds aggregator).

### Code searches (1 completed, 2 submitted and withdrawn; 4 budget)

| # | Query | Result |
|---|---|---|
| 1 | anytime_td log_loss | 20 files across about 15 repos; relevant: NickAltstein/Propstein src/td_backtest.py (read), ethanlee1276/App engine/devigfit.py and tdfeatures.py, dmboynton56/sports-edge data-core/models/nfl_anytime_td_v1_metrics.json, kevk2005/nflsim backtest.py, k6iith/keifpicks anytime_td_v1.0.json, curtisdearing/tailstail ml_ranker.py, Gin-G/sharp-edge calibrate_nfl.py, Risky-Scout/nflprops calibration modules (not opened) |
| 2 | anytime touchdown brier | Submitted to the shared queue, did not return after about 25 minutes behind other workers; withdrawn by me. No result used. |
| 3 | implied probability median bookmakers outlier | Never submitted (queued behind query 2; withdrawn with it). No result used. |

Only one code search returned a result; the cross-book outlier code vocabulary was therefore not swept.

## Repos seen from repo search

| Repo | Stars | License | Last push | Verdict | Reason | Found by query numbers |
|---|---|---|---|---|---|---|
| andrew-eglevsky/nfl-predictor | 0 | none | 2026-12-11 | INSPECTED, idea borrow (model-vs-market harness, Kalshi TD prices as second witness) | No license; game and parlay README claims unverified; model-weight 0.3 market blend is a default; no TD-vs-market numbers published in README | 8 |
| anthonygombos7-stack/NFL-TD-Model | 0 | NOASSERTION | 2026-12-28 | INSPECTED, grade: highest relevance, process and test-definition borrow; not adoptable | Proprietary license; Vegas implied team total is a model input; own market check shows market beats model on 981 rows (claim); stale-line subset n=52 null | 1,9 |
| carterrsorensen-hash/touchdown-odds | 0 | none | 2026-12-27 | INSPECTED, process borrow (pre-set pass marks, final test run once, design fingerprint) | No license; spread/total features (ablation published); no player-level market comparison; QB model failed its own test and says so | 8 |
| CHZN1/nfl-anytime-td-model | 0 | MIT | 2026-10-03 | INSPECTED, pass | MIT; ROC-AUC and PR-AUC only, no Brier/log loss/market comparison; fixed edge thresholds | 9 |
| mega-byte2600/nflprops | 0 | MIT | 2026-12-08 | INSPECTED, pass (candid negative only) | MIT; yardage and TD-count marginals, raw fits poorly calibrated by its own test; no scorer-market or outlier content | 4 |
| seidcubro/priorline | 2 | NOASSERTION | 2026-12-27 | INSPECTED, small process borrow (promotion rule) | NOASSERTION license (ideas only); candid negative on out-predicting the market; any_td random forest, no TD numbers read | 11 |
| sports-data-hq/nfl-props-backtest | 0 | MIT | 2026-12-07 | INSPECTED, pointer only | MIT; one season, hindsight-picked players, closing median price; describes favorite-longshot gap on anytime TD (tiny n); no strategy | 4,9 |
| TransferSportal/TransferSportal | 0 | none | 2026-12-28 | INSPECTED, reject | No license; social-content automation; hand-weighted score, not a calibrated probability; no README | 1 |
| LeSingh1/edge-nfl | 1 | MIT | 2026-06-07 | Inspected shallow, reject | MIT; 94.7% accuracy and log loss 0.184 on 1.04M synthesized lines, a flattering headline on synthetic data; no market comparison | 4,11 |
| mleopold2/td-edge-analytics | 0 | none | 2026-12-23 | Inspected shallow, reject | No license; README one line, three files (app.py only) | 8,9 |
| nishmeh/nfl-touchdown-prediction-ml | 1 | none | 2026-01-10 | Inspected shallow, reject | No license; Polymarket/Kalshi prices as model inputs (doctrine-incompatible); README feature list only, nothing graded | 8 |
| realjeffreyau/Sportbook-Prop-Analyzer | 0 | MIT | 2026-10-10 | Inspected shallow, reject | MIT; NBA/WNBA cross-book dashboard, no model evaluation; wrong sport | 6 |
| sypher-eng/linefield | 0 | none | 2026-09-22 | Inspected shallow, reject | No license; static page (index.html plus icons); no README, nothing to grade | 6 |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | Seen, not inspected | Name/description only: Automated NBA and NFL and NHL player prop projection and research dash | 11 |
| Algovisiontrading/nfl-props-ev | 0 | none | 2026-11-14 | Seen, not inspected | Name/description only: NFL player props EV dashboard (model estimates, not bets) | 11 |
| AndrewAOh/nfl-prop-model | 0 | none | 2026-10-22 | Seen, not inspected | Name/description only: NFL player prop modeling and evaluation | 11 |
| AndyGiorgio/NFLTouchdownPredictions | 0 | none | 2025-05-23 | Seen, not inspected | Name/description only: Predicting NFL touchdown scorers using logistic regression and player  | 8 |
| cgrossko/NFL_Stats_Prediction_Model | 0 | none | 2024-05-07 | Seen, not inspected | Name/description only: This is a Python prediction model project that takes data from the 202 | 8 |
| chatbotlpsg/PYTHON_NFL_Anytime_TD_Scorer_V2 | 0 | none | 2026-10-14 | Seen, not inspected | Name/description only | 9 |
| coverend401/NFL-player-props-model | 0 | none | 2026-12-28 | Seen, not inspected | Name/description only: Personal NFL player props analytics tool | 11 |
| dmontellano/Player_Stat_Prediction | 2 | MIT | 2024-09-26 | Seen, not inspected | Name/description only: This Python script predicts NFL QB, RB, and WR stats using polynomial  | 8 |
| Emmanuel-Chukwuma/NFL_touchdown_prediction | 0 | none | 2025-02-12 | Seen, not inspected | Name/description only | 8 |
| GHASS19/QB_Touchdown_Prediction_Capstone | 0 | none | 2023-04-23 | Seen, not inspected | Name/description only: Predicting TDs a QB will throw in a game | 8 |
| GinoMariello/nfl-prop-model | 0 | NOASSERTION | 2026-12-03 | Seen, not inspected | Name/description only: Weekly NFL player stat projections, calibrated prop probabilities and  | 11 |
| gridiron-numbers/gridiron-numbers.github.io | 0 | none | 2026-12-28 | Seen, not inspected | Name/description only: NFL Analytics dashboard: model picks, betting and player prop results, | 11 |
| gsterk23/nfl-prop-predictor | 0 | none | 2026-06-17 | Seen, not inspected | Name/description only: NFL player prop predictor using XGBoost and normal distribution modeli | 11 |
| haresh38/NFL-Players-Predicting-Passing-Touchdowns | 0 | none | 2024-07-12 | Seen, not inspected | Name/description only: I coded a prediction model using the RandomForest Classifier and data  | 8 |
| hatpat10/__nfl-betting-model-v1 | 1 | none | 2025-10-29 | Seen, not inspected | Name/description only: PROBABLY THE BEST VERSION - Data-Driven Predictions for NFL Games and  | 11 |
| jdc141/nfl-picks | 0 | none | 2026-10-26 | Seen, not inspected | Name/description only: Weekly NFL anytime-TD parlay picks (auto-published) | 9 |
| JFields83-code/fields-field-report | 0 | none | 2026-12-28 | Seen, not inspected | Name/description only: Weekly NFL Anytime TD projections and Top 10 leaderboard built on roll | 9 |
| KevinBrumaghin/HitRateBets | 0 | none | 2026-01-02 | Seen, not inspected | Name/description only: NFL Prediction Model site for Player Props and Game Lines | 11 |
| khadile/key-number | 0 | none | 2026-12-27 | Seen, not inspected | Name/description only: Key Number: NFL betting models and board (game lines, player props, li | 11 |
| KhiProspere41/ThePulse | 0 | MIT | 2026-08-24 | Seen, not inspected | Name/description only: Football betting odds aggregator and pick tracker with live sportsbook | 13 |
| kylewish19/wshl-x-nfl-player-props-model | 0 | none | 2026-12-28 | Seen, not inspected | Name/description only: NFL PLAYER PROPS | 11 |
| lsteellm29-coder/nfl-predictor | 0 | none | 2026-09-21 | Seen, not inspected | Name/description only: NFL win-probability + anytime-TD-scorer predictor: team-level stats vs | 9 |
| mafervg/NFL-touchdown-prediction | 0 | none | 2023-09-29 | Seen, not inspected | Name/description only: Model prediction based on Nick Wan's youtube tutorial | 8 |
| maxlakin2003/nflinjuriesproject | 0 | none | 2026-09-16 | Seen, not inspected | Name/description only: Injury-aware NFL player-props pipeline: XGBoost delta-from-trailing-ba | 11 |
| namithmohan18/NFL-Touchdown-prediction | 0 | none | 2025-02-26 | Seen, not inspected | Name/description only | 8 |
| NaNoBotCo/prostar-magic | 0 | CC-BY-4.0 | 2026-12-24 | Seen, not inspected | Name/description only: One page for Prostar Magic Shop, Kotchasarn Road, Chiang Mai: props wi | 6 |
| Nicowirz/nfl-props | 1 | none | 2026-09-25 | Seen, not inspected | Name/description only: NFL player-prop and game-outcome betting model | 11 |
| notsmrt/NFL-prop-model | 0 | none | 2026-11-16 | Seen, not inspected | Name/description only: My new model for predicting NFL player props in sports betting markets | 11 |
| npatel0126/free-throw | 0 | none | 2026-11-11 | Seen, not inspected | Name/description only: Free NBA player prop research: hit rates, matchups, projections and li | 6 |
| popcawn/cfb-td-predictor | 0 | none | 2026-12-27 | Seen, not inspected (wrong sport) | College football; description says Vegas-anchored Monte Carlo (market input) | 10 |
| pranityadav19/NFL-Quarterback-Touchdown-Prediction | 1 | none | 2025-09-03 | Seen, not inspected | Name/description only | 8 |
| prayagpadwal/NFL-prediction-touchdowns | 0 | none | 2024-03-02 | Seen, not inspected | Name/description only: Predictive Analysis | 8 |
| qweasdzxc1/Stepan69 | 3 | none | 2020-09-30 | Seen, not inspected | Name/description only: #include <a_samp> #include <a_mysql> #include <mxINI> #include <crashd | 13 |
| Rogerio111/Rogerio | 16 | none | 2015-08-27 | Seen, not inspected | Name/description only: <!DOCTYPE html> <html> <head> <meta charset="utf-8"> <meta http-equiv= | 6,13 |
| Ronald106/Surviv.io | 61 | none | 2020-03-08 | Seen, not inspected | Name/description only:  <!doctype html> <html lang='en'>   <head>     <!-- Meta Properties -- | 13 |
| RyanSavoia/NFL-anytime-TD-team-analysis | 0 | none | 2025-10-02 | Seen, not inspected | Name/description only: anytime touchdown team TD projections | 9 |
| tecmosuperhawk/twin-parlay-football-ratings | 0 | MIT | 2026-11-25 | Seen, not inspected | Name/description only: College football projections model and NFL player prop model | 11 |
| tylerippolito1104/nfl-prop-model | 0 | none | 2026-10-07 | Seen, not inspected | Name/description only: NFL player prop betting model built in R | 11 |
| zacarywebb/nfl-betting-model | 0 | MIT | 2026-09-18 | Seen, not inspected | Name/description only: Calibrated Monte Carlo model for NFL player props, with a research ter | 11 |
| ZekeRomero/SPORTSEDGEPRO | 0 | none | 2026-12-19 | Seen, not inspected | Name/description only: Rule-based confidence model for NFL sides, totals and player props, wi | 11 |

## Repos seen only from code search (not inspected unless noted)

| Repo | File | Verdict |
|---|---|---|
| NickAltstein/Propstein | src/td_backtest.py | INSPECTED (see above); Apache-2.0 |
| ethanlee1276/App | engine/devigfit.py, engine/tdfeatures.py | Metadata read (no license, pushed 2026-12-28, 'My sports app'); files not opened. Name suggests a de-vig fit worth a look in a later sweep |
| dmboynton56/sports-edge | data-core/models/nfl_anytime_td_v1_metrics.json | Not inspected |
| kevk2005/nflsim | nfl-sim/src/nflsim/backtest.py | Not inspected (simulator; game-level) |
| k6iith/keifpicks | models/anytime_td_v1.0.json, backend/models/* | Not inspected |
| curtisdearing/tailstail | nflvalue/ml_ranker.py | Not inspected |
| Gin-G/sharp-edge | backend/scripts/calibrate_nfl.py | Not inspected |
| Risky-Scout/nflprops | src/nflprops/calibration/*, publication/public_ready.py | Not inspected (separate from mega-byte2600/nflprops) |
| NickAltstein/Propstein, AddversitY/coach, pknsubuga07/pl-forecast, sawjoshuakyi/josh_test_desk, 1024Adam/sports-analytics-ml, gregoryharper84-ship-it/WOW-Dashboard | various | Not inspected |