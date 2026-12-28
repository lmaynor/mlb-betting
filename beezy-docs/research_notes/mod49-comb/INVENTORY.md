# Inventory, MOD-49 (nba-steals-thick) comb, 2026-12-27

Read-only. Helper: the shared throttled cached GitHub helper (search-repos, search-code, repo, readme, tree, file). Stars, license and last push are from the search or repo API at run time (the search API reports pushed date only; stars where shown). A license of "none" means the API reported no license (default copyright, ideas only).

## Query record

Repo searches (14, the full budget):

| # | Query | Result |
|---|---|---|
| 1 | nba steals prediction | 3 hits, all noise (MVP predictor, rookie steals-in-the-draft, a React betting app) |
| 2 | nba steals prop | 0 |
| 3 | steals player props model | 1 hit, noise (2016 unrelated repo) |
| 4 | nba player props brier | 0 |
| 5 | nba player props calibration | 9 hits, all NBA player-prop repos (the main yield) |
| 6 | nba steals poisson | 0 |
| 7 | nba player props walk-forward | 13 hits (second main yield) |
| 8 | nba prop negative binomial | 1 hit (GradyO21/Prop-EV-Calculator, points only) |
| 9 | nba player props CLV | 2 hits (OlisaAsielue/nba-player-props-model, Absinthe-007/DK-Research-Bot) |
| 10 | basketball steals model | 1 hit, noise (2021 student project) |
| 11 | nba steals blocks props | 0 |
| 12 | nba defensive stats prop | 1 hit (jameshammondiii/NBA_Player_Prop_Simulator) |
| 13 | player_steals odds | 0 |
| 14 | nba stocks props model | 0 |

Code searches (4, the full budget):

| # | Query | Result |
|---|---|---|
| 1 | steals negative binomial nba | 20 hits; real ones: sportsdataverse-py (nba_player_props.py, fit_player_rate_prior.py), emets393/new-wagerproof (nba_props_count_model.py), jmattingly30/betdesk, thizzmasta510/nfl-prop-app, rswittmann3/Polymarket; the rest numpy/ydb vendored copies and a 2012 paper note |
| 2 | steals_per_game brier calibration nba | 2 hits, both Rithvik09/NBA-Player-Props-Analyzer (src/models.py, scripts/train_models.py) |
| 3 | player_steals negative binomial | 20 hits, spread across small repos (list below under "seen from code search") |
| 4 | steals_rate opponent turnover nba prop | 0 hits |

Per-repo calls beyond search: readme x10 (two returned 404), tree x10, repo metadata x3 (sportsdataverse-py, new-wagerproof, Rithvik09), file x6 (fit_player_rate_prior.py, nba_player_props.py, nba_prediction_constants.py, nba_props_count_model.py, NBA_PROPS_COUNT_BRIEF.md, NBA_PROVEN.md first 12,000 chars; a README for tools/models/nba_prediction and the sdv tree filter returned 404 or nothing).

## Inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | BORROW IDEAS (grading) | Library with an NB steals prop leg: tier shrinkage by pseudo-minutes, per-stat dispersion, CRPS fit, held-out season check with game-day and player clustered bootstrap. Thin form, no market comparison. |
| emets393/new-wagerproof | 0 | none | 2026-12-28 | BORROW A FRAME | Poisson / NB / empirical-bucket pricing of steals and others, graded at T-60 against blind-under on identical rows. Claimed steals NB delta vs blind under +0.00 (n = 2,635). ROI-graded; market-in-features for props unverified. |
| Rithvik09/NBA-Player-Props-Analyzer | 0 | none | 2026-11-24 | REJECT | Lists steals; 11 market features in the schema (doctrine-incompatible); no steals numbers; heuristic 75/25 blend. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | IDEA-LEVEL ONLY | Honest NOT_READY gating, single day of odds so no evidence; minutes HMM and teammate-shock modules by file name (not read). PTS/REB/AST. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | PEER, NO BORROW | PTS/REB/AST, XGBoost + PyMC + lineup shifts, model next to Kalshi mid, no EV claim, as-of clock. Nothing new to us; no steals. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | REJECT | 52 candidates scored on one test set with selection policies on the same set; PTS/REB/AST/3PM; no steals. |
| Roho9/nba-props | 0 | none | 2026-11-26 | PEER, NOTE | Honest null (no qualifying picks, validation not passed); minutes x rate design; claims ESPN public JSON carries DK prop lines (needs its own ToS check before any use). |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | CONTEXT ONLY | Capture-only tape of NBA prop lines and Kalshi/Polymarket; market list has no steals series. |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | REJECT | AUC headline; validation against synthetic lines built from its own private features; PTS/REB/AST. |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | REJECT | Private source; ROI and 75.9 percent hit-rate headline; bins chosen on the backtest; points and assists only. |

## Seen, not inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | SKIPPED (README skim) | PTS/AST/REB, trust-aware calibration, no steals; no evidence section read. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | UNREADABLE | README fetch returned 404 (renamed or removed). |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | UNREADABLE | README fetch returned 404. |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | NOT INSPECTED | Isotonic calibration + EV; points projection per description. |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | NOT INSPECTED | Gradient-boosted per-stat models, probabilities; budget. |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | NOT INSPECTED | PrizePicks analytics; budget. |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | NOT INSPECTED | EV engine with injury/matchup data; stale. |
| Syrreall/nba-model | 0 | none | 2026-12-10 | NOT INSPECTED | Game and prop models vs books with walk-forward backtest per description. |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | NOT INSPECTED | NFL/NBA projections, edge and parlay engine; MVP. |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | NOT INSPECTED | XGBoost over/under, SQLite, walk-forward per description. |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | REJECT ON DESCRIPTION | Description leads with a 64 percent win rate (flattering metric). |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | NOT INSPECTED | PrizePicks ML, SHAP, backtesting. |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | NOT INSPECTED | Kalshi trading bot (game markets); out of scope (execution). |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | NOT INSPECTED | Projects performance vs lines. |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | NOT INSPECTED | Prediction and parlay engine. |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | NOT INSPECTED | Points prop NB regression with market blending (market blending = doctrine-incompatible as a model). |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | NOT INSPECTED | Points model, point-in-time feature store, XGBoost residual vs a 10-game baseline per description. |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | NOT INSPECTED | DK props research on GitHub Actions; also a code hit (app/engine/statboard.py). |
| jameshammondiii/NBA_Player_Prop_Simulator | 0 | none | 2026-05-26 | NOT INSPECTED | Opponent defensive rating, usage, rest; also a code hit for query 3. |
| SplashCodeNomad/stat-lock-vibe | 0 | Apache-2.0 | 2026-03-06 | REJECT | React betting app UI. |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | REJECT | MVP predictor, not props. |
| tejaspd/NBA-Rookie-Prediction- | 0 | none | 2017-05-12 | REJECT | Rookie study. |
| derpatron666/uh-something | 4 | none | 2016-04-19 | REJECT | Unrelated. |
| vyabor/Does-a-Basketball-Player-in-his-prime-Play-More-Than-Others- | 0 | MIT | 2021-05-23 | REJECT | Age study, not a model. |

## Seen from code search only (not inspected; metadata not fetched)

From code search 1: jmattingly30/betdesk (models/oddspapi/props_backtest.py), thizzmasta510/nfl-prop-app (src/nba_model.js), rswittmann3/Polymarket (pm_edges/nba_props.py), saiemgilani/Sports-Research-Papers (2012 NBA player performance paper note); plus vendored numpy copies (ydb-platform/ydb, ydb-platform/nbs, SonarSource/python-test-sources, numpy/numpy, pypy/numpypy), noise.
From code search 3: GoSteelers88/sports-betting-trends (scripts/python/stat_models.py), benyetra/YetAI (backend/app/services/fair_price/lines.py), devinhanif/basketball_predictions (reports/half_points_2026-10-12.md), rikko1012/grader (sports/markets.py), rshah34/tipsheet (src/tipsheet/features/props.py), SamBamCH/ivan (src/ivan/sports/nba/projection/market.py), Rodantmat/Alphadog (nba/*), KammartA1/NBA-PRA-APP (nba_engine.py), alandominguez92/AIMPLIFIED (tools/nba-market-backtest.md), Absinthe-007/DK-Research-Bot (app/engine/statboard.py), jamesbrown1417/NBL (Models/props/R/prop_model_functions.R), Ronlewis483/market-edge-ai (dual_agent/sports_player_prop_predictions.py), plus our own repo, AndrewSerulneck/Trivia-Predictions, Skiru/bet, anthony-mccrovitz/Overlay, sebastiandiazcol/football_etl_pipeline (not NBA steals). Every one is unverified for steals content; a future sweep should look at ivan, tipsheet, YetAI and jamesbrown1417/NBL first.
