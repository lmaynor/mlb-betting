# INVENTORY - MOD-47 comb (NBA rebounds + assists), 2026-12-27

Read-only; shared throttled cached helper only; no clone, no owner contact. Stars, license, last push are the GitHub API fields as returned on 2026-12-27 (license null = no license = default copyright, ideas only). Repo-search results show truncated descriptions; verdicts on non-inspected repos are from search metadata only and are reject-by-relevance unless stated.

## Query record

Repo searches (14), all run through `comb_gh.py search-repos`. Result counts in brackets.

1. `nba rebounds assists prediction` [12]
2. `nba player props brier` [0]
3. `nba player props calibration` [9]
4. `nba assists rebounds model` [20]
5. `nba rebounds log loss` [0]
6. `nba pra prediction` [2]
7. `nba player prop walk-forward` [13]
8. `nba prop negative binomial` [1]
9. `nba props CLV` [2]
10. `nba rebounds assists copula` [0]
11. `nba props de-vigged` [1]
12. `nba rebounds negative binomial` [0]
13. `nba minutes simulation props` [0]
14. `nba props expected calibration error` [0]

Code searches (4), `comb_gh.py search-code`:

1. `player_rebounds_assists brier` [first three returned about 20 hits each, many irrelevant dictionary-file noise; the fourth returned none]
2. `points rebounds assists copula correlation` [first three returned about 20 hits each, many irrelevant dictionary-file noise; the fourth returned none]
3. `negative binomial rebounds assists simulation` [first three returned about 20 hits each, many irrelevant dictionary-file noise; the fourth returned none]
4. `log_loss devig player_assists` [first three returned about 20 hits each, many irrelevant dictionary-file noise; the fourth returned none]

In-depth reads (calls through the helper): repo metadata for all 10; README for 9 (propedge and vemana05 returned 404); trees for merrittocratic/nba-props and RonTonPeso/nba_alpha_prop; files: merrittocratic docs/decisions.md and docs/project_summary.md, nba_alpha_prop docs/results/m5-xgb.md and one m4 replay, Roho9 docs/METHODOLOGY.md. Metadata-only calls on four code-search hits.

Brier and log-loss terms returned almost nothing on repo search (GitHub ANDs terms); the productive queries were domain plus 'calibration', 'walk-forward', and plain domain sweeps.

## Repos inspected in depth

| repo | stars | license | last push | verdict and reason |
|---|---|---|---|---|
| merrittocratic/nba-props | 0 | none | 2026-12-27 | IN DEPTH. Most relevant: stat model + minutes-first simulation, closing line yardstick not input, leak audit. No RA evidence. Ideas only (no license). |
| Roho9/nba-props | 0 | none | 2026-11-26 | IN DEPTH. NB + shared minutes/script draws, combos fit on summed series; blends with market and uses closing spread as input: incompatible as a model. Ideas only. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | IN DEPTH. Point-in-time provenance, XGBoost+PyMC; MAE and Brier vs rolling-mean baseline only, no market grading. No combos. MIT. |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | IN DEPTH. HistGB per stat incl REB_AST direct, Gaussian CDF, hand-set blend. No market grading. Pass. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | IN DEPTH. CatBoost/XGBoostLSS ZINB, 52 candidates, claimed Brier per stat, no combo, no market comparison. MIT. Pass. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | IN DEPTH. Quantile ensemble, conformal, fail-closed NOT_READY; MAE only. Pass; process posture matches. |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | IN DEPTH. Claims 75.9% hit/+38% ROI; gate bins chosen on same walk-forward; source private. REJECT as evidence. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | IN DEPTH attempt; README 404, metadata only. Description: calibrated, walk-forward, MC parlay simulator. Not graded. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | IN DEPTH attempt; README 404 (3 KB stub). Not graded. |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | IN DEPTH. README only, shipped pickles, learning loop on audit misses; no eval numbers. Pass. |

## Metadata-only (surfaced by code search)

| repo | stars | license | last push | verdict and reason |
|---|---|---|---|---|
| mikydna/parlay | 0 | MIT | 2026-07-04 | Path `nba_data/minutes_prob/model.py`; minutes model, unread. Watch if T2 minutes is revisited. |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 (as returned) | MLB-oriented, paths named market_anchor/ladder_calibration; market-anchored: incompatible; reject. |
| EdgarParra565/player-performance-forecaster | 1 | none | 2026-12-08 | Points-focused simulation.py; unread; reject for this row. |
| lucasbhatia/SlipEdge | 0 | none | 2026-06-01 | props/simulation.py; unread; reject for this row. |

Other repos named in code-search results (paths only, not inspected, rejected as not relevant or not evidenced): phillbennett021423/CoDev_cloud, Christbey/picksports, Ronlewis483/market-edge-ai, troxgb/-carolina-odds-edge, rshah34/tipsheet, filthycashout/betp-app-, Wynne2/True_Prob_AI, cooperross399/cbb-betting-lab, KammartA1/NBA-PRA-APP, Risky-Scout/cbb-originator, pradazay1-code/Sports-betting-model, bgoldman22-code/NBA-DDTD-RESEARCH, bgoldman22-code/RRMODEL, pbmconsulting-hub/SmartAI-NBA, Treezyeasye/dailysharppicks, jjimenez132/SB-ALGO, MukundaKatta/sports-betting-analytics, akilatrades/sports-market-maker, imnotaCTO/chachingAI, AndrewSerulneck/Trivia-Predictions, unimaginative-artist/SOMA, bryanrg22/Lambda-Rim-Info, georgemunoz1-ui/sports-model, halliburtonjb49-collab/PROP-INTELLIGENCE, cameronlaxton/Omega, terrydupree/glowing-octo-guacamole, steveo1287/SharkEdge. The correlation-named ones (SmartAI-NBA engine/correlation.py, True_Prob_AI parlay_copula.py, bgoldman22 estimate-copula.mjs for double-double/triple-double) are parlay or DDTD tools, not RA joint-PMF pricers; unread. The rest of the code hits were dictionary-file noise (zxcvbn, perlweeklychallenge, word lists).

## Other repos seen via repo search (search metadata only), all rejected for this row

Reason code A = point-estimate projector, MAE or accuracy only, no market grading and no joint RA treatment; B = no license and tiny or stale; C = other sport or unrelated; D = market-blended or trains on market (doctrine), noted where known.

| repo | stars | license | last push | queries | verdict |
|---|---|---|---|---|---|
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | 1 | D? DraftKings research bot; not graded: NFL & NBA DraftKings player-prop research on free GitHub Actions: projected stat lines, scores and w |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | 1 | A: Predicts NBA player prop over/unders with XGBoost, using a SQLite database of game logs and a walk-f |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | 1 | D/execution bot; out of scope: Kalshi NBA quant trading bot - scans live NBA markets on Kalshi, detects edges using ML models and M |
| Djonesggc/nba-player-performance-predictor | 0 | none | 2026-03-19 | 1 | A: AI model that predicts NBA player Points + Rebounds + Assists using historical game data. |
| FrancisDacian/Data_analysis_practice_NBA_prediction | 1 | none | 2019-12-30 | 1 | C (not a player-prop model): Data analysis practice |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | 1 | D (points NB + market blending); not RA: NBA points prop pricing model: negative binomial regression, market blending and a Streamlit app |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | 1 | A: Player Props Platform: NFL/NBA player projections, edge and parlay engine, FastAPI + Streamlit MVP,  |
| Harshul-Bagri/StatsChef | 3 | GPL-3.0 | 2025-03-04 | 1 | A (GPL-3.0; projection, 2025): NBA player projection model which aims to predict player statistics (points, rebounds and assists) f |
| JuanEstebanCardenas/NBA_prediction | 0 | none | 2026-06-05 | 1 | A: NBA PRA player prop prediction engine using machine learning. |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | 1 | A: NBA player prop projection model (isotonic calibration + EV) |
| LiamSzymonski/NBA-Plus-Minus-Investigation | 0 | none | 2026-08-09 | 1 | C (not a player-prop model): This project addresses whether assists, rebounds, and steals could predict NBA players? average plus |
| Mykeil-tzul/nba-player-predictor | 0 | none | 2026-11-15 | 1 | A: CourtIQ is a machine learning app that forecasts next-game points, rebounds, assists, and PRA for fi |
| NawalCode/nba-predictor | 0 | none | 2026-04-12 | 1 | A: NBA Player Performance Predictor built using JavaScript and the BallDontLie API. Users can search pl |
| NotDvaid/nba-player-predictor | 0 | none | 2026-04-18 | 1 | A: Machine learning project that predicts NBA player performance (points, rebounds, assists) using hist |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | 1 | A (points only; XGBoost residual vs 10-game baseline): NBA player-points model: point-in-time Postgres feature store, XGBoost residual model beating a 10-g |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | 1 | A: ? ML-powered NBA player prop prediction engine / 64% win rate / Stacked Ensemble (XGBoost + LightGBM |
| Syrreall/nba-model | 0 | none | 2026-12-10 | 1 | A: NBA win probability, spreads, totals and player props vs. sportsbook lines, with walk-forward backte |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | 1 | A: Apex Court - an end-to-end NBA prediction and parlay engine. Scrapes 6 seasons of NBA data, trains s |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | 1 | A: ML pipeline for NBA/WNBA player prop predictions on PrizePicks - SHAP analysis, backtesting, walk-fo |
| alessisheinman/NBA-Player-Prediction | 0 | none | 2025-11-28 | 1 | A: NBA player performance predictor using XGBoost to forecast next-game points, assists, and rebounds.  |
| anandjss/DraftStatsProject | 0 | none | 2023-10-03 | 1 | C (not a player-prop model): This project uses a multivariate regression model to predict an NBA rookie's cumulative stat line (p |
| conrad10100/nba-predictor | 0 | none | 2026-12-21 | 2 | A: Daily NBA player points/rebounds/assists predictions with self-tuning models |
| conrad194/NBA_prediction | 0 | none | 2026-04-20 | 2 | A: Models for predicting players ppg, rebounds and assists |
| franciscomrato/NBA_Prediction_Model | 0 | MIT | 2026-08-02 | 2 | A: Calibrated ML pipeline for NBA player points, rebounds and assists, backtested against historical sp |
| jaykwon2/NBA_outcomes_classification | 0 | none | 2022-03-23 | 1 | C (not a player-prop model): The goal of this project is to create classification models that predict the outcome (win or lose) o |
| jiehoonn/nba-player-predictions | 1 | none | 2025-12-11 | 1 | A: Predict a player?s points, rebounds, or assists in a future game based on recent performance, oppone |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | 1 | A: <!DOCTYPE html> <html lang="en" class="dark"> <head>     <meta charset="UTF-8">     <meta name="view |
| joemastro/NBA-Python-ML | 0 | none | 2026-02-03 | 2 | A: NBA Predictor: XGBoost model to forecast player stats (points, assists, rebounds) using NBA API data |
| jvilla121/NBARegressionModel | 0 | none | 2021-08-08 | 1 | C (not a player-prop model): Looking to see which variables can best predict a players' Versatility Index (rating measuring a pla |
| k-braj9/NBA-player-stat-predictor | 0 | none | 2026-08-30 | 1 | A: A project where users can enter the name of any player that has played a game in the 2024-2025 NBA R |
| kennethyan90/NBA-LSTM-Forecasting | 0 | none | 2026-05-24 | 1 | A: LSTM-based deep learning system for NBA time series forecasting, including points, rebounds, assists |
| liamkinnally/nba-scoring-model | 1 | none | 2026-09-08 | 1 | A: Machine learning pipeline for predicting NBA player points, assists, and rebounds using historical g |
| lobsterjay/NBA-PAR-Predictor | 1 | none | 2023-04-11 | 1 | A: NBA Points, Assists, and Rebounds (PAR) Prediction using NumPy, Linear Regression, and Polynomials |
| matiahasmasan/nba-v1 | 0 | none | 2025-05-18 | 1 | C (not a player-prop model): A web application that predicts NBA game outcomes using machine learning. The model is trained on hi |
| mikey2lee/NBA-Python-ML | 0 | none | 2026-02-04 | 2 | A: NBA Predictor: XGBoost model to forecast player stats (points, assists, rebounds) using NBA API data |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | 2 | A: NBA Prop AI - A Flask API that provides AI-powered predictions for NBA player props (points, assists |
| nicolai-mage/NBA-Projection-Model | 0 | none | 2026-05-15 | 1 | A: This is a NBA player projection model aimed at forecasting a player's points, rebounds, assists and  |
| psar0006/NBA_Models | 0 | none | 2026-11-12 | 1 | A: Repo containing models that predict Points, Rebounds and Assists a player is going to get per game |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | 1 | A: A sports analytics model that projects NBA player performance against prop lines using historical ga |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | 1 | A: Propulse is an NBA player prop EV engine that combines real-time stats, injury data, and matchup ana |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | 1 | A: Machine learning pipeline for NBA player prop predictions using walk-forward validation and advanced |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | 1 | A: AI-powered NBA player prop analytics platform using machine learning, statistical forecasting, proba |
| vihaannalluri-cyber/nba-player-stat-model | 0 | none | 2026-07-27 | 1 | A: Predict NBA player points, rebounds, and assists from historical game data. |
