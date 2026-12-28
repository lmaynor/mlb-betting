# Inventory: MOD-06 comb (NCAAB game-line models), 2026-12-27

Stars / license (API field) / last push are as returned by the shared helper on 2026-12-27. "Depth" says how much was read: D = README plus named analysis or doc files; R = README only; M = search metadata only.

## Query record

Repo searches (14 of 14 budget):
1. ncaab brier -> no results
2. ncaab log loss -> no results
3. college basketball brier -> no results
4. college basketball calibration -> Akuhn0608/college-basketball-market-efficiency; ChristianVerdin/ncaab-analytics-case-studies
5. ncaab walk-forward -> quadm-research/ncaab-model-validation
6. ncaab clv -> bettheover2020/ncaab-clv-tracker
7. march madness brier -> Felix-hash9898/ncaa-march-madness-2026; hemanthreddyllm/march-madness-2026
8. kenpom model -> j-ed35/cbb_model; hibbettkenneth/Cbb2, CbbX, Cbb; jaypatel4055/Kenpom_Model; Chase-McD/KenPomModel; chadallison/kenpom_cbb; aaronjdanielson/statistical-kenpom
9. ncaab spread model -> Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads; Tyler-Watts24/NCAAB-Point-Spread_Predictor
10. college basketball walk-forward -> heimweh17/court-lab; chrismcguirk07/cbb-betting-model
11. ncaab efficiency ratings -> no results
12. college basketball log loss -> AbhinavSE/PredictionWinningBasketBall
13. ncaab closing line value -> no results
14. ncaab predictive model -> justdoitDT/NCAABmachineLearning; datacates/ncaabaseball; Jayblack23/ncaab-predictive-model; Chalamar/Ncaab-predictive-modeling; seang1121/ncaab-MarchMadness-Trend-analysis; Arzate14/sports-betting-model-ncaab; dannyharlan05/ncaab-nba-predictor; jbartosch3/NCAABasketballAnalytics; gwjp19/NCAAB-GAME-ANALYZER; MattDaviz/ncaab.machinelearning; Tyler-Watts24/NCAAB-Point-Spread_Predictor

Code searches (4 of 4 budget):
1. ncaab brier_score walk_forward -> jacknola/sports-data-platform (backend/app/services/ml/trainer.py); mazycksekou/Institutional-Multi-Market-Research-And-Capital-Allocation-Platform; josh6011/AI.royaley; Vc9002/model-prediction. Generic multi-sport platforms, not NCAAB-specific; not inspected.
2. college basketball log_loss closing line -> mopsha/betlab-portfolio (NHL backtest); sportsdataverse/sportsdataverse-py (docs/docs/guides/modeling.md); microsoft/FLAML; sports-data-hq skills; Refefer/propagon; ckujawa68/betting-model (engine/scoreboard.py). Not NCAAB models; not inspected.
3. adjusted efficiency tempo brier -> tiamole/march-machine-learning-mania-2026 (docs/BRIER_TARGET_STRATEGY.md, Kaggle tournament); er4l1m4d/Baysed (EFFICIENCY_STUDY.md); remainder unrelated word lists and corpora. Not inspected.
4. ncaab calibration closing -> same hits as search 2 (betlab-portfolio, sportsdataverse-py, FLAML, sports-data-hq skills, propagon, ckujawa68/betting-model); results were still arriving from the shared queue at write time; nothing new relevant.

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| heimweh17/court-lab | 0 | none | 2026-12-27 | D | Borrow ideas (B1, B6, nulls list) | Walk-forward, frozen shadow, log loss/Brier with clustered intervals, admits selection bias; no market comparison; no license so ideas only |
| aaronjdanielson/statistical-kenpom | 0 | none | 2026-11-22 | D | Borrow ideas (B3) | Same construction family as MOD-06 (chained ridge ratings, prior carry, home anchor, off/def correlation); rating-error study, no market, no win-prob scoring |
| ChristianVerdin/ncaab-analytics-case-studies | 0 | MIT | 2026-11-10 | D | Borrow ideas (B2, B4, B6) | Best published market comparison (Brier gap 0.0056 on 1,189 games), Murphy decomposition, roster/portal prior study; model fed by KenPom ratings |
| gwjp19/NCAAB-GAME-ANALYZER | 1 | MIT | 2026-12-27 | D | Reference point (B1) | Possession-level Monte Carlo graded vs a pre-tip exchange price; behind market by 0.021 log loss; discloses its own null; backtest and market data not in repo |
| chrismcguirk07/cbb-betting-model | 0 | none | 2026-12-24 | D | Pass as model; data lead (B5) | Market is an input (Layer 2 residual, "anchored vs open"); gate chosen on the eval; does not beat the close on RMSE by its own table; ESPN historical odds ingest is the lead |
| quadm-research/ncaab-model-validation | 0 | MIT | 2026-08-05 | D | Process reference | Walk-forward margin harness with hashes and leakage tests; MAE only, no market, no probabilities |
| Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads | 0 | none | 2026-10-23 | D | Reject | Spread is a model input; away policy chosen on test-season results |
| Akuhn0608/college-basketball-market-efficiency | 0 | none | 2026-06-17 | D | Reference number only | 2021-22 closing market Brier 0.1793 / log loss 0.5336 on 5,342 games; no model |
| Felix-hash9898/ncaa-march-madness-2026 | 0 | none | 2026-08-02 | R | Reject | Tournament only, Kaggle, third-party Massey inputs |
| hemanthreddyllm/march-madness-2026 | 0 | none | 2026-05-22 | M | Reject | Same Kaggle tournament population |
| seang1121/ncaab-MarchMadness-Trend-analysis | 2 | MIT | 2026-04-07 | R | Reject | Bracket points and accuracy headline, seed as market proxy |
| bettheover2020/ncaab-clv-tracker | 0 | none | 2026-12-28 | R | Reject (note) | Daily DraftKings totals snapshots via Actions, no analysis, README is the title only |
| j-ed35/cbb_model | 2 | none | 2026-04-11 | R | Reject | Empty README; "kenpom and odds api" model, market input |
| Chase-McD/KenPomModel | 0 | GPL-3.0 | 2022-12-19 | R | Reject | One-line README, stale; GPL |
| hibbettkenneth/Cbb, Cbb2, CbbX | 0 | none | 2025-12 | M | Reject | "KenPom Model", no metrics shown |
| jaypatel4055/Kenpom_Model | 0 | none | 2021-12-28 | M | Reject | Stale |
| chadallison/kenpom_cbb | 0 | none | 2025-03-31 | M | Reject | Exploratory analysis |
| Tyler-Watts24/NCAAB-Point-Spread_Predictor | 0 | none | 2025-01-08 | M | Reject | R spread predictor, stale |
| AbhinavSE/PredictionWinningBasketBall | 0 | none | 2020-06-01 | M | Reject | Stale |
| justdoitDT/NCAABmachineLearning | 3 | none | 2024-08-24 | M | Reject | Stale, no metrics in description |
| datacates/ncaabaseball | 0 | none | 2026-03-25 | M | Reject | Baseball |
| Jayblack23/ncaab-predictive-model | 1 | none | 2026-01-02 | M | Reject | No description |
| Chalamar/Ncaab-predictive-modeling | 0 | none | 2026-06-10 | M | Reject | 2018-19 ACC only |
| Arzate14/sports-betting-model-ncaab | 0 | none | 2025-02-23 | M | Reject | Generic |
| dannyharlan05/ncaab-nba-predictor | 1 | none | 2026-11-19 | M | Reject | Generic |
| jbartosch3/NCAABasketballAnalytics | 0 | none | 2026-08-11 | M | Reject | Clustering/classification analytics |
| MattDaviz/ncaab.machinelearning | 0 | none | 2020-02-27 | M | Reject | Kaggle, stale |
| jacknola/sports-data-platform | n/a | n/a | n/a | M | Reject | Multi-sport platform surfaced by code search |
| mopsha/betlab-portfolio | n/a | n/a | n/a | M | Reject | NHL backtest surfaced by code search |
| sportsdataverse/sportsdataverse-py | n/a | n/a | n/a | M | Reference | Our upstream data library; docs/guides/modeling.md surfaced, not read |
| tiamole/march-machine-learning-mania-2026 | n/a | n/a | n/a | M | Reject | Kaggle tournament |
| er4l1m4d/Baysed | n/a | n/a | n/a | M | Reject | Surfaced by code search, not NCAAB-specific as far as seen |
