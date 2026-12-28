# Inventory: MOD-54 comb (NBA triple-double), 2026-12-27

Surface: GitHub repo search and code search through the shared throttled read-only helper (comb_gh.py). Owner contact: none. Stars, license and last push are the API fields at search time; "n/a" means the repo came from a code-search hit, which does not return those fields, and was not looked up.

## Query record

Repo searches (13 of 14 budget):

1. nba triple double prediction -> 2 hits
2. triple double probability -> 1 hit (unrelated)
3. nba triple-double model -> 2 hits (same two as query 1)
4. triple double brier -> 0
5. nba player props calibration -> 9 hits
6. nba triple double log loss -> 0
7. triple-double nba -> 8 hits
8. nba triple double walk-forward -> 0
9. nba player prop model brier -> 0
10. nba rebounds assists points simulation -> 0
11. nba monte carlo player props -> 10 hits
12. nba prop model calibration -> 6 hits (all already seen in query 5)
13. triple double classifier -> 1 hit (unrelated)

Code searches (3 of 4 budget):

1. triple_double brier_score -> 15 hits, relevant: lenoirmath122-dev/nba-pronos (train_doubledouble_model.py)
2. triple_double log_loss nba -> 20 hits, relevant: lenoirmath122-dev/nba-pronos
3. td_prob nba player calibration -> 16 hits, relevant: bgoldman22-code/NBA-DDTD-RESEARCH (BUILD_SUMMARY.md, ddtd/monte_carlo_sim.py, ddtd/train_model_v3.py)

Reading calls beyond searches: README, tree and file reads on the repos marked "in depth" or "tree only" below. A 404 on a README means the file is not named README.md at the root.

## Inspected in depth (9)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| bgoldman22-code/NBA-DDTD-RESEARCH | 0 | none | 2026-06-01 | Reject as model; cautionary parallel | Dedicated DD/TD pipeline. Backtest on invented odds; own audit files report realized-minutes leakage (fixed) and extreme top-bucket TD overconfidence; TD edge -0.6% on 32 picks, "DO NOT BET TD" (claims). No license: ideas only. Feeds B1, B2. |
| lenoirmath122-dev/nba-pronos | 0 | none | 2026-12-27 | Reject as model; one guardrail | Disposable RandomForest DD/TD classifier inside a prediction-game app; temporal 80/20, Brier and log loss vs constant rate, bucket calibration table; comment notes class_weight=balanced broke calibration. Feeds B3. |
| eduardo00-fv/nba-props-model | 0 | NOASSERTION | 2026-08-17 | Process note only | Write-up repo, PTS/AST/TRB/3P; playoff holdout, MAE only 2-4% over rolling average, Platt scaling disclosed as in-sample; minutes experiment (true minutes help, pregame signal does not). Feeds B2. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Process note only | PTS/REB/AST, XGBoost + PyMC, point-in-time feature clocks, Brier and calibration reports, no EV claims. Not TD. Feeds B2. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Reject | 93.22% hit rate at an 85% probability threshold on a previously inspected season; 52 candidates on one test set; no market baseline; the README itself says it is not forward evidence. |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | Reject | Hit-rate tables by threshold; blend weight chosen by pooled-Brier grid search on the audit set; Gaussian marginals; no market baseline. |
| carlo88uy/NBA-Triple-Double-Prediction | 0 | MIT | 2025-12-15 | Reject | LR and XGBoost with undersampling and class weights; F1, ROC-AUC, confusion matrix; no Brier, log loss or baseline probability. |
| timop26/triple-double-predictor | 0 | none | 2025-12-24 | Out of scope | In-game (live) TD gradient-boosting model plus Streamlit app; README 404; tree and R overview only; no evaluation found. |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Infrastructure pointer | Raw prop-line and Kalshi/Polymarket snapshot capture (open, morning, close; credit cap; immutable files). No model, no TD market in its source list. |

## Tree or metadata only (2)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Not graded | Poisson/NegBin prop models with calibration and backtest modules; README 404; no TD. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Not graded | Description claims walk-forward validation and a Monte Carlo parlay layer; has a correlations module; no README at root; no TD. |

## Seen in search results, not opened

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Hishiva0401/olympics | 0 | none | 2022-04-06 | Reject | Tokyo Olympics analysis; unrelated. |
| pjcampbe11/Music-Research | n/a | n/a | n/a | Reject | Unrelated (matched "classifier"). |
| patrickhuang94/triple-double | 0 | none | 2021-01-27 | Reject | NBA Node API; not a model. |
| raquelcreis/triple-double-nba-api | 1 | none | 2023-06-09 | Reject | Counts past triple-doubles through nba_api; no prediction. |
| ferolifil/triple-double | 0 | none | 2026-10-30 | Reject | Local NBA data lakehouse (Airflow, dbt, Superset); no model. |
| kenneththomas/nba_atd | 0 | none | 2023-04-01 | Reject | "Almost a triple double" tracker; no model. |
| ethanyeany/Triple-Double-Bot | 0 | MIT | 2025-01-06 | Reject | Bot that finds past triple-doubles; no prediction. |
| santos22/tripledbl | 0 | none | 2016-11-29 | Reject | Web app showing last-game triple-doubles; stale. |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not opened | Prop projection with isotonic calibration and EV; PTS/REB/AST-type prop repo, not TD. |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Not opened | Multi-market prop engine, trust-aware calibration; not TD. |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not opened | Prop analytics app; not TD. |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not opened | Prop EV engine; not TD. |
| ArkoSamad11/Monte-Carlo-NBA-Prop-Pricing-Engine | 0 | MIT | 2026-09-02 | Not opened | Implied-volatility calculator for player props; not TD. |
| spon7ge/heatcheck | 0 | none | 2026-05-17 | Not opened | MCMC for points props; not TD. |
| hdiajs41-svg/edgepulse-sport-analytics | 0 | none | 2026-12-11 | Not opened | Multi-sport predictions and odds app; low signal. |
| freshened/nba-prop-analytics | 3 | MIT | 2024-12-24 | Not opened | Fetch-and-analyze toolset; stale. |
| gsakul21/nba-parlay-generator | 0 | none | 2026-06-02 | Not opened | Parlay optimizer; not TD. |
| pranavcheedalla/propsim | 1 | none | 2026-09-20 | Not opened | C++ Monte Carlo prop app; not TD. |
| huntersenseirope/csufoz | 0 | none | 2026-12-26 | Not opened | Same description as propsim (likely a copy); not TD. |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Not opened | Kalshi trading bot; market-driven, doctrine-incompatible as a model; not TD. |

## Code-search hits not opened (no metadata fetched)

reidhoch/fastbreak (NBA API client; matched on a field name), Rithvik09/NBA-Player-Props-Analyzer (src/models.py, scripts/train_models.py), forfexes/prop-hunter, Keyvaniath/bpleone-betting, galamshalem/pick-and-roll, benyetra/YetAI, Rodantmat/Alphadog, walkerxavier496-prog/nba-twin-lab (daily review JSON; audit scripts), filthycashout/betp-app-, kevinsigey/predictor-hub, kevinsigey/Sports_Predictor, KammartA1/NBA-PRA-APP, felip40-t/nba-stats-model, Absinthe-007/DK-Research-Bot, stat-api/stat-api, ethanlee1276/App, CFlem900/dfs-lineup-optimizer, decal/werdlists (noise). All n/a for stars, license and last push. None named triple-double in the matched path; Rithvik09/NBA-Player-Props-Analyzer and walkerxavier496-prog/nba-twin-lab are the two a later sweep should open first.
