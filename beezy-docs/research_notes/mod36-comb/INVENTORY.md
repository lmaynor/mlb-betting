# Inventory, MOD-36 comb (NBA PRA / combo totals / DD-TD), 2026-12-27

Read-only through the shared throttled GitHub helper. Stars, license (API field; none means default copyright, ideas only) and last push (UTC) as reported on 2026-12-27. Descriptions are the repo's own and are claims. ASCII only; non-ASCII characters were stripped.

## Query record

Repo searches (13, each capped at 20 results). The helper caches results, so a repeat returned the cached list:

1. `nba player props`: 20 results
2. `nba pra prediction`: 2 results
3. `nba props brier`: 0 results
4. `nba player props calibration`: 9 results
5. `nba points rebounds assists model`: 20 results
6. `nba player props walk-forward`: 13 results
7. `nba props log loss`: 0 results
8. `nba double double prediction`: 3 results
9. `nba props calibration`: 11 results
10. `nba points rebounds assists`: 20 results
11. `nba props walk-forward`: 13 results
12. `nba double double model`: 4 results
13. `nba player props CLV`: 2 results

Note: queries 6 and 11 differ only by a hyphen and returned the same 13 repos. Planned searches `nba prop model xgboost` and `nba minutes projection model` were not run (stopped to hold the budget); `nba double double prediction` and `nba double double model` cover double-double ground, and a triple-double phrasing was not run.

Code searches (4):

1. `pra copula minutes nba`: 20 hits
2. `KXNBAPRA`: 20 hits
3. `player_points_rebounds_assists brier`: 20 hits
4. `double_double probability monte carlo nba`: 20 hits

Code-search hits (path-level only, noise removed; a repo is opened only where the table below says so):
- `pra copula minutes nba`: KammartA1/NBA-PRA-APP, Wynne2/True_Prob_AI, devinhanif/basketball_predictions, johndoe9787/nba-free-model, omkarganda/NBA_Stats_Prediction, pillcosbey/Sports-analysts-, shryesth/nba-betting-engine, thelabpicks/thelab
- `KXNBAPRA`: DiegoDeLaVara/nba-edge, RonTonPeso/nba_alpha_prop, SCUS3/scuseBET, Zach5232/chalk-talk-nfl, akilatrades/sports-market-maker, aliu2298/edge-machine, austi20/nfl-prop-predictor, bw496915-cmyk/Sports-desk-ops, chrisnls/nfl-props, cryptoteatime/matchday, d-anielcode/NBA-player-stat-forecasting, devinhanif/basketball_predictions, kel-reid/Kalshi-Trading-Bot, machina-sports/sports-skills, rikko1012/grader, wwilliams05/Glazer
- `player_points_rebounds_assists brier`: Christbey/picksports, KammartA1/NBA-PRA-APP, Rodantmat/Alphadog, Ronlewis483/market-edge-ai, Wynne2/True_Prob_AI, anthony-mccrovitz/Overlay, chrisnls/nfl-props, filthycashout/betp-app-, mikydna/parlay, phillbennett021423/CoDev_cloud, rshah34/tipsheet, troxgb/-carolina-odds-edge
- `double_double probability monte carlo nba`: AndrewSerulneck/Trivia-Predictions, KammartA1/NBA-PRA-APP, Rodantmat/Alphadog, colesprou/DFS-Engineering, forfexes/prop-hunter, lmaynor/mlb-betting, ndaly111/PolymarketAlerts, pbmconsulting-hub/SmartAI-NBA, pbmconsulting-hub/smart-pick-pro-dev, stat-api/stat-api, walkerxavier496-prog/nba-twin-lab

Self-hit: our own `lmaynor/mlb-betting` appeared on the double-double code search (our own build report). Excluded.

## Repos seen from repo search, and repos opened

| Repo | Stars | License | Last push | Verdict and reason |
|---|---|---|---|---|
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | INSPECTED IN DEPTH. C. No license. Hit-rate reporting; blend weight tuned on graded picks; PRA by summing components. |
| JuanEstebanCardenas/NBA_prediction | 0 | none | 2026-06-05 | INSPECTED IN DEPTH. F, reject. PRA random forest; 100% win rate / 18.2% ROI claim after in-sample calibration; no license. |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | INSPECTED IN DEPTH. A- for method. Same architecture as MOD-36 (minutes, rates, copula, PRA, DD/TD); strict walk-forward and leak audit; grades mean error vs close, not de-vigged probabilities; tip-off version uses game spread/total (market input); no license, ideas only. Borrows 1-6. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | INSPECTED IN DEPTH. B-. MIT. Pts/reb/ast only, point-in-time clock, Brier vs its own baseline not market. Borrow 5. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | INSPECTED IN DEPTH. B- process only. NOT_READY gating, no results, no license. |
| Roho9/nba-props | 0 | none | 2026-11-26 | INSPECTED IN DEPTH. B+ honest null. PRA n=481 Brier model 0.2723 vs de-vigged market 0.2480; blend weight goes to about 0; no license. Report-format borrow (8). |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | INSPECTED IN DEPTH. D, reject. Private source; 75.9% hit rate / +38% ROI claim; bin policy selected on evaluation. |
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | INSPECTED IN DEPTH. A as method (MIT, archived). Pre-registered null vs Kalshi mid; one-sided-quote midpoint artifact. Borrow 7. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Metadata + tree only (README not returned). MIT. Poisson props engine with an evaluation folder; not graded. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Metadata + tree only. No license, no README. Has minutes model, calibration, synthetic-line backtests; not graded. |
| parlayparlor/nba-prop-prediction-model | 35 | MIT | 2024-12-20 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| igfox/AdvantageOfDoubling | 27 | none | 2018-03-08 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| matthew-hoty/nba-player-prop-analysis-shiny | 23 | none | 2022-10-30 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| WFord26/BetTrack | 21 | MIT | 2026-09-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| lazarobeas/NBAProject | 10 | none | 2024-01-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| potternate/PropBet | 9 | MIT | 2025-02-14 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| nihalafs11/StatsPicksNBA | 8 | none | 2024-07-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| RayJiazy/NBAplayer_Performance_Pred | 8 | none | 2024-06-13 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| zvandehy/DataTrain | 7 | Apache-2.0 | 2023-01-20 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| akhilpenumudy/NBA-Player-Prop-Cheat-Sheet-Maker | 6 | none | 2025-02-01 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| snandyala13/AIBall | 3 | none | 2026-11-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| syvert-h/NBA-Parlay-Probability-App | 3 | none | 2024-11-28 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| SamAduG1/statscout | 3 | none | 2026-06-30 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Harshul-Bagri/StatsChef | 3 | GPL-3.0 | 2025-03-04 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| degenhoops/nba-player-props-scraper | 2 | MIT | 2026-10-26 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| mmyoung77/betModel | 2 | none | 2024-04-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| dilligak2362/Nba_Player_NextGame_Prizepicks_Model | 2 | none | 2026-01-23 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| TanayB1741/sportsbetting | 2 | none | 2026-11-23 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Levrk/nbaSim | 2 | none | 2022-12-12 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| michelnicholas/PlayerProps | 1 | none | 2025-08-26 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| FrancisDacian/Data_analysis_practice_NBA_prediction | 1 | none | 2019-12-30 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| liamkinnally/nba-scoring-model | 1 | none | 2026-09-08 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| texasbe2trill/hooplyticsR | 1 | MIT | 2026-04-24 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| lobsterjay/NBA-PAR-Predictor | 1 | none | 2023-04-11 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| dsaunders11/nbaStats | 1 | MIT | 2023-04-24 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| G070109/ClutchWare | 0 | none | 2024-01-18 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| mark-war/nba-agent-2025 | 0 | none | 2025-12-31 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| GoshoTrifonov/NBA | 0 | none | 2026-12-26 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| arbbets/NBA-Player-Props | 0 | none | 2025-01-20 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| knutsontanner812-max/nba-props-analyzer | 0 | none | 2026-01-21 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| vihaannalluri-cyber/nba-player-stat-model | 0 | none | 2026-07-27 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| conrad10100/nba-predictor | 0 | none | 2026-12-21 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| franciscomrato/NBA_Prediction_Model | 0 | MIT | 2026-08-02 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| psar0006/NBA_Models | 0 | none | 2026-11-12 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Djonesggc/nba-player-performance-predictor | 0 | none | 2026-03-19 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| nicolai-mage/NBA-Projection-Model | 0 | none | 2026-05-15 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| mikey2lee/NBA-Python-ML | 0 | none | 2026-02-04 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| joemastro/NBA-Python-ML | 0 | none | 2026-02-03 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| NotDvaid/nba-player-predictor | 0 | none | 2026-04-18 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Mykeil-tzul/nba-player-predictor | 0 | none | 2026-11-15 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| k-braj9/NBA-player-stat-predictor | 0 | none | 2026-08-30 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| anandjss/DraftStatsProject | 0 | none | 2023-10-03 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| jaykwon2/NBA_outcomes_classification | 0 | none | 2022-03-23 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| jalent27/DataLearnBballSalaryProjection | 0 | none | 2026-08-04 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Syrreall/nba-model | 0 | none | 2026-12-10 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| carlo88uy/NBA-Triple-Double-Prediction | 0 | MIT | 2025-12-15 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| timop26/triple-double-predictor | 0 | none | 2025-12-24 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| CanadaBadiane/Sportex | 0 | none | 2026-07-20 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| yuri10101042/ProjetoApostas | 0 | MIT | 2026-07-28 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| dho1115/NBA_Stats_Table | 0 | none | 2018-06-30 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| shinigami555/nba-stats-predictor | 0 | none | 2026-12-27 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| cecilrolle16/nba-player-props-agent | 0 | none | 2026-12-03 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| Anindith-Ram/NBA-Player-Prop-Analyst | 0 | MIT | 2026-01-13 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| shaiyaan/nba-stats | 0 | none | 2025-01-12 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| joshgreenman1973/nba-leaders-horserace | 0 | none | 2026-11-03 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| SuhasG239/nba-player-projections | 0 | none | 2026-11-09 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| souppman/NBA-Loracle | 0 | none | 2025-11-25 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| kennethyan90/NBA-LSTM-Forecasting | 0 | none | 2026-05-24 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | Not inspected; description sounds on topic (walk-forward, calibration or pipeline claim). Unexamined lead, no grade. |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | Not inspected. Description triage: generic prop tool, dashboard, student project, scraper, wrong sport, or stale; no strength claim in the description. |

## Repos opened that came from code search

| Repo | Stars | License | Last push | Verdict and reason |
|---|---|---|---|---|
| KammartA1/NBA-PRA-APP | 0 | none | 2026-06-08 | INSPECTED IN DEPTH. D, reject. PRA/DFS possession sim marketing, no evaluation numbers, no license; DFS scraper with bot-detection bypass. |
| aliu2298/edge-machine | 2 | none | 2026-12-28 | INSPECTED IN DEPTH. B process. Paper-tracked pipeline; prereg for a Kalshi KXNBAPRA fade lane with disclosed slice selection (t 1.48); no license. Borrow 8. |
| shryesth/nba-betting-engine | 1 | MIT | 2026-04-19 | Metadata + README head only. MIT. Architecture-first, claims CLV and walk-forward; market-aware decision layer; no results seen. Not graded. |
| johndoe9787/nba-free-model | 0 | none | 2026-08-10 | README head only. Reject: LLM verdict engine, no evaluation. |
| thelabpicks/thelab | 0 | none | 2026-12-28 | README head only. Reject: NFL anytime-TD app (wrong sport), surfaced by a code search. |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 | README head only. Reject: MLB prop-line Workers pack, stray path hit. |
| stat-api/stat-api | 1 | MIT | 2026-11-19 | Metadata + README head. Reject: data-vendor SDK index, not a model. |
| mikydna/parlay | 0 | MIT | 2026-07-04 | Metadata + tree names only (no README). MIT. Has minutes_prob and calibration_map modules; not graded. |

Code-search-only repos not opened (names only, no metadata pulled): AndrewSerulneck/Trivia-Predictions, Christbey/picksports, DiegoDeLaVara/nba-edge, Ronlewis483/market-edge-ai, SCUS3/scuseBET, Wynne2/True_Prob_AI, Zach5232/chalk-talk-nfl, akilatrades/sports-market-maker, anthony-mccrovitz/Overlay, austi20/nfl-prop-predictor, bw496915-cmyk/Sports-desk-ops, chrisnls/nfl-props, colesprou/DFS-Engineering, cryptoteatime/matchday, d-anielcode/NBA-player-stat-forecasting, devinhanif/basketball_predictions, filthycashout/betp-app-, forfexes/prop-hunter, kel-reid/Kalshi-Trading-Bot, machina-sports/sports-skills, ndaly111/PolymarketAlerts, omkarganda/NBA_Stats_Prediction, pbmconsulting-hub/SmartAI-NBA, pbmconsulting-hub/smart-pick-pro-dev, phillbennett021423/CoDev_cloud, pillcosbey/Sports-analysts-, rikko1012/grader, rshah34/tipsheet, troxgb/-carolina-odds-edge, walkerxavier496-prog/nba-twin-lab, wwilliams05/Glazer.

## Reasons used in the rejects
- Hit rate or ROI as the headline, no probability score against a de-vigged price.
- Selection of bins, thresholds or blend weights on the data that grades them.
- Private source with a showcase of results.
- Wrong sport or wrong market (MLB, NFL, game lines) surfaced by a shared keyword.
- Data vendors and scrapers (no model).
- License of none means ideas only, never code.
