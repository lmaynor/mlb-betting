# Inventory - MOD-11 comb (NCAA men's basketball game lines), 2026-12-27

Star counts, licenses and last-push dates are from the GitHub API through the shared helper on 2026-12-27 (license "none" = no license, default copyright, ideas only). "Inspected" means metadata plus README plus tree plus any named files listed; "seen" means a search row only. Nothing was run or cloned.

## 1. Query record

Repo searches (13): 
1. college basketball brier -> 0 results
2. ncaab log loss -> 0
3. ncaa basketball calibration -> 4
4. march madness brier -> 4
5. ncaab spread model -> 2
6. college basketball walk-forward -> 2
7. ncaab closing line value -> 0
8. kenpom prediction model -> 8
9. ncaab win probability -> 3
10. college basketball ratings model -> 7
11. cbb elo walk-forward -> 0
12. ncaab moneyline model -> 0
13. college basketball ece -> 1

Code searches (4):
1. ncaab brier calibration -> 20 rows (Vc9002/model-prediction, bgoldman22-code/NCAAMBBModel, ckujawa68/betting-model among them, plus unrelated bet-tracker/prop repos)
2. college basketball log_loss walk_forward -> 6 rows (ckujawa68/betting-model, Vc9002/model-prediction, others unrelated or multi-sport)
3. ncaab closing line devig -> 20 rows (devig tooling, odds-API notebooks, geversden/march_madness closing-line scripts; mostly not CBB models)
4. kenpom brier -> 20 rows (Kaggle March Mania entries and sportsdataverse-py)

Files and pages read beyond READMEs/trees (through the helper): heimweh17/court-lab analysis/REPORT.md, analysis/availability.md, analysis/ROSTER.md; ChristianVerdin studies 02 and 05 READMEs; chrismcguirk07/cbb-betting-model src/cbb_model/backtest/walk_forward.py (header only); ckujawa68/betting-model docs/models/cbb-ratings-v1.md; Vc9002/model-prediction outputs/ncaab/ncaab_full_model_261128.md and ncaab_inv_calibration_261127.md.

## 2. Inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---:|---|---|---|---|
| ChristianVerdin/ncaab-analytics-case-studies | 0 | MIT | 2026-11-10 | BORROW (ideas) | Paired scoring vs KenPom and de-vigged market, Murphy decomposition, no-look-ahead rules, published nulls; market only as benchmark/witness; one-day drop, small market subset (1,189 games). |
| heimweh17/court-lab | 0 | none | 2026-12-27 | BORROW (process, nulls) | True walk-forward 2019-25, frozen then scored once on 2026 (5,752 games), day-clustered paired bootstrap, 108 variants disclosed, forward-lock shadow; availability/recruit/coach nulls; no market grading; not our population exactly. |
| ckujawa68/betting-model | 0 | none | 2026-12-28 (API) | BORROW (process only) | Model card states market-free CBB ratings model loses to closing spread (LL 0.7331 vs 0.6931, 24,509 games, claimed); champion/challenger promotion rule; blend challenger is doctrine-incompatible; picks repo. |
| chrismcguirk07/cbb-betting-model | 0 | none | 2026-12-24 | PASS | Monthly expanding walk-forward is genuine, but layer 2 trains on the market line and a BPI gate is an imported model; headline chosen post hoc on the scoring set; its own closing-line table is near flat. |
| Vc9002/model-prediction | 0 | none | 2026-12-26 | PASS | Concludes the best prediction is the line; market is an input; real-money cohorts with removed gates; useful public scale for line-implied LL (0.5244 val / 0.5190 holdout, claimed). |
| Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads | 0 | none | 2026-10-23 | PASS | Market spread is a feature; MAE gains of 0.01-0.03 points; selective policy 187-113 chosen on 2024-25 results, 2026 previously touched. |
| Akuhn0608/college-basketball-market-efficiency | 0 | none | 2026-06-17 | PASS | Market-only analysis, one season (2021-22), no forecasting model; one public data point (market LL 0.5336, Brier 0.1793, claimed). |
| mattgennarelli/bracket-brain | 0 | MIT | 2026-12-24 | PASS | Tournament only; Brier 0.1606 is in-sample with end-of-season ratings, by its own README. |
| roni-altshuler/march_madness_predictor | 0 | NOASSERTION | 2026-12-26 | PASS | Tournament archive; forecast record "not yet scored"; save-before-tip display rule only. |
| bgoldman22-code/NCAAMBBModel | 0 | none | 2026-04-06 | REJECT | Plan and scaffold with TODO modules; no evaluation. |

## 3. Seen, not inspected (from search rows)

| Repo | Stars | License | Last push | Note |
|---|---:|---|---|---|
| steele-bo/ncaa-basketball-rankings | 0 | none | 2026-12-27 | "ratings, game projections and a tracked betting model"; metadata fetched only; LEAD, worth a later look. |
| danielh325/UPENN-Data-Science | 1 | MIT | 2026-12-27 | "custom Elo ratings against regression, Bayesian and sequence models"; LEAD. |
| 13finn04-cmd/college-hoops-model | 0 | MIT | 2026-11-19 | Tempo-free ridge ratings and predictions; LEAD. |
| solizco/ncaa_four_factor | 0 | MIT | 2026-12-01 | Four Factors EDA and logistic regression on 120k games; descriptive, low value. |
| College-Basketball-Algorithm (ColinLee2004) | 0 | none | 2026-04-27 | "reverse-engineered KenPom-inspired rating model"; no evaluation seen. |
| ktodd55/simthespread college basketball simulator | 0 | none | 2026-02-13 | Score simulator; no evaluation seen. |
| AileshS/Womens-March-Madness-Prediction-Comp | 0 | none | 2026-11-19 | Women's basketball; out of population. |
| ColinDonahoe119/Basketball-in-game-win-prob | 1 | none | 2026-08-24 | In-game win probability, not pregame lines; out of population (see in-game rows elsewhere in the registry). |
| Felix-hash9898/ncaa-march-madness-2026 | 0 | none | 2026-08-02 | Kaggle March Mania entry; tournament only. |
| hemanthreddyllm/march-madness-2026 | 0 | none | 2026-05-22 | Kaggle entry, claimed Brier 0.1229; tournament only. |
| Ishankasare/march-mania-2026 | 0 | MIT | 2026-09-14 | Kaggle ensemble; tournament only. |
| Tyler-Watts24/NCAAB-Point-Spread_Predictor | 0 | none | 2025-01-08 | R spread model; stale. |
| ncreeley20/march-madness, ShashSriv/2025MarchMadnessModel, sammccain1/MarchMadness_Predictions, tonycao-tamu/march-madness-prediction, gavin-bulthuis/March-Madness-Prediction, robel-mulugeta/march-madness-model, ethangold3/...GoldPom, JustusVermaakSkystrm/ncaa-hoops-predictor | 0-1 | mixed | 2024-2026 | KenPom-feature bracket or tournament entries; tournament only or not evaluated against a market. |
| ajreinhard/NCAAB | 1 | none | 2018-08-26 | Stale win-probability library. |
| gwjp19/NCAAB-GAME-ANALYZER | 1 | MIT | 2026-12-27 | Score/win-probability predictor with Monte Carlo; no evaluation read; low-signal. |
| digsallday/Beating-the-House... | 12 | none | 2018-06-12 | Old academic-style market study. |
| Jackson-Fogt/ou-basketball-possession-analytics | 0 | none | 2026-08-14 | Player shot-creation analytics; unrelated. |
| thesamdroid/MarchMadnessVibes, kkkalpana/cmpt-353-..., JonathenMarin/March-Mardness, ceshorma/march_machine_learning_mania, kevniu95/ncaa26, ledmaster/ml-mania-2026, hurchey/NCAA-Basketball-Machine-Learning-Prediction, sportsdataverse/sportsdataverse-py | n/a | n/a | n/a | Code-search rows; Kaggle/tournament entries or a data library (sportsdataverse-py is the data source several repos cite, not a model). |
| Other code-search rows (bet trackers, devig tools, parlay API notebooks, geversden/march_madness closing-line scripts, JacobiusMakes/parlayapi-notebooks) | n/a | n/a | n/a | Tools or multi-sport trackers; none showed a college basketball model graded against a closing line. |
