# Inventory: MOD-52 (NBA assists) comb, 2026-12-27

Read-only public inspection through the shared throttled cached helper. No clone, nothing run, no owner contacted. Search was via GitHub API repo search and code search; dates and star counts are as returned by the API on 2026-12-27.

## Query record

### Repo searches (13 distinct queries; budget 14)

| # | Query | Result |
|---|---|---|
| 1 | nba assists prediction | 19 hits, all hobby/generic points-rebounds-assists predictors |
| 2 | nba assists brier | 0 hits |
| 3 | nba player assists model | 20 hits, generic |
| 4 | nba assists over under | 1 hit (TanayB1741/sportsbetting, a Claude skill) |
| 5 | nba assist prop | 10 hits, hit-rate tools and dashboards |
| 6 | nba props calibration | 11 hits; the useful cluster (calibration + props) |
| 7 | nba assists log loss | 0 hits |
| 8 | nba assists calibration | 0 hits |
| 9 | nba assists walk-forward | 0 hits |
| 10 | nba player props calibration | 9 hits, overlaps #6 |
| 11 | nba prop betting model | 20 hits (cap), mostly ROI-claim hobby repos |
| 12 | nba assists negative binomial | 0 hits |
| 13 | nba player props CLV | 2 hits |

Note: GitHub repo search ANDs terms, so the "assists" + metric-term crosses (#2, #7, #8, #9, #12) return nothing. The field reports strength, where it reports it at all, for points/rebounds/assists pooled, never assists alone.

### Code searches (4 distinct queries; budget 4)

| # | Query | Result |
|---|---|---|
| C1 | assists brier nba | 20 hits; surfaced Propstein (src/nba_model/DECISIONS.md), honestygfymodel, betlab-style repos |
| C2 | player_assists calibration ECE | 20 hits, mostly unrelated (Dota/Deadlock protobufs); surfaced Skiru/bet calib.py, devinhanif/basketball_predictions |
| C3 | negative binomial assists nba | 20 hits; surfaced RRMODEL, betlab-portfolio, AIMPLIFIED, niksmdmarketing/NFLFutures |
| C4 | assists over under log_loss | 20 hits; surfaced RRMODEL phase38 assists classifier, mokeyzz1 enhanced assists, hacksumn/NBA-Prop-Maker |

One further code search ("tracking potential assists repo:seantanger/nba-props-research") was started by mistake and killed by the worker before any result returned; nothing from it was used. No result is counted.

### In-depth inspections (10; budget 10)

README (and, where noted, one named evaluation file), metadata and file tree through the helper:
seantanger/nba-props-research (README, workspace/README.md, workspace/REPORT.md first 12,000 characters), franciscomrato/NBA_Prediction_Model (README to 12,000 characters), omedakbari/nba-edge-model (README, DECISIONS.md), RonTonPeso/nba_alpha_prop (README, docs/results/m5-xgb.md, docs/model_card.md), letonny/nba-player-prop-prediction (README, docs/milestone4-results.md), anaborne/kalshi-prop-calibration (README, RESULTS.md first part), Soskid107/nba-prop-engine (README), praveenpuviindran/propedge (tree, metadata; README 404), merrittocratic/nba-props (README, tree), NickAltstein/Propstein (README, tree).
Metadata-only lookups (not counted as in-depth): bgoldman22-code/RRMODEL, mopsha/betlab-portfolio, Skiru/bet, mokeyzz1/nba-betting-ai, alandominguez92/AIMPLIFIED, hacksumn/NBA-Prop-Maker.

## Every repo seen

| Repo | Stars | License (API) | Last push | Verdict and reason |
|---|---|---|---|---|
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | INSPECTED. MIT, archived. Pass on model; process borrow. Pre-registered null: public-data forecast vs Kalshi mid on NFL+NBA props; finding that a one-sided mid is not a probability. |
| franciscomrato/NBA_Prediction_Model | 0 | MIT | 2026-08-02 | INSPECTED. MIT. Pass. Pts/reb/ast quantile ensemble; MAE vs own-history baselines and self-referential ECE; P&L only on points; no market log loss/Brier. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | INSPECTED. MIT. Pass. CatBoost/XGBoostLSS/NGBoost; exploratory 85%-confidence selection hit rate 93% on a reused season; Brier on author-chosen thresholds; no market comparison. |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | INSPECTED. No license. Pass (watch). README is capture-only (raw prop and Kalshi/Polymarket snapshots, 3 snapshots per game); description claims a simulation model benchmarked to de-vigged closes but no results are published in what was read. Active (pushed 2026-12-27). |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | INSPECTED. No license. Pass. Hit-rate-by-confidence reporting; 40% L10 blend weight tuned on pooled Brier; no market baseline. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | INSPECTED (stub). MIT. Pass. Tree has Poisson model, calibration and backtest modules and unit tests, but repo is ~3 KB reported size, no README (404), single-day history; nothing evaluable. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | INSPECTED. MIT. Pass; process note. Normal-band XGBoost/PyMC, Brier vs own baseline only, explicit point-in-time clocks, 'no EV claims'. |
| seantanger/nba-props-research | 0 | none | 2026-11-05 | INSPECTED. Best find. No license (default copyright): ideas only. Honest pre-registered NBA props study incl. assists with player-tracking features; null on holdout; market-anchored betting rule is doctrine-incompatible as a model, a harness/process borrow. |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | INSPECTED. MIT. Pass. Daily workflow tool with BET/LEAN/WATCH tiers and audit; README reports no strength metrics. |
| aadi-shah26/nba-prop-bet | 0 | none | 2026-12-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| akronnie55/NBA-Betting-Analyzer | 0 | none | 2026-12-15 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| alessisheinman/NBA-Player-Prediction | 0 | none | 2025-11-28 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| andyhernandezmx-0713/effectivepramouse | 0 | none | 2026-03-13 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Anindith-Ram/NBA-Player-Prop-Analyst | 0 | MIT | 2026-01-13 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| anshs527/nba-betting-model | 1 | none | 2026-01-14 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Buba-Ale/nba-business-analytics | 0 | none | 2026-12-06 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| cameronlaxton/SportsAssistantK7 | 0 | none | 2026-12-27 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| cecilrolle16/nba-player-props-agent | 0 | none | 2026-12-03 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| conrad10100/nba-predictor | 0 | none | 2026-12-21 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| conrad194/NBA_prediction | 0 | none | 2026-04-20 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| daniel-aifullstack/sports-betting-system | 2 | none | 2026-08-02 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| DanielTomaro13/Basketball-Modelling | 2 | MIT | 2026-09-21 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| davidanagy/nba-assists-prediction | 0 | MIT | 2021-03-20 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| davidmaemoto/CS229-Rebound-ML-Project | 1 | MIT | 2024-12-10 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| DevanshDaxini/Sports-EV-Bot | 18 | none | 2026-05-26 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Djonesggc/nba-player-performance-predictor | 0 | none | 2026-03-19 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| djswag15/PropPulse | 0 | none | 2026-02-16 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| DMO-CS/ParlayML | 0 | none | 2025-12-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Dracosolos123/sports-prediction | 0 | none | 2024-12-15 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| ejjlittle/ev-betting-model | 6 | MIT | 2025-05-09 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Harshul-Bagri/StatsChef | 3 | GPL-3.0 | 2025-03-04 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| J-Nguyeners/NBA-Model | 0 | none | 2025-03-27 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| JGuiRa/NBA-Stats-Prop | 0 | none | 2026-12-22 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| jiehoonn/nba-player-predictions | 1 | none | 2025-12-11 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| joemastro/NBA-Python-ML | 0 | none | 2026-02-03 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Jquiroz08/NBA-prop-tool | 1 | none | 2025-03-19 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| jvilla121/NBARegressionModel | 0 | none | 2021-08-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| k-braj9/NBA-player-stat-predictor | 0 | none | 2026-08-30 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| kennethyan90/NBA-LSTM-Forecasting | 0 | none | 2026-05-24 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| kpundhir/Prop-Model | 5 | none | 2025-08-02 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| ladams1204/SportsBookEdge | 0 | none | 2026-04-19 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| liamkinnally/nba-scoring-model | 1 | none | 2026-09-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| LiamSzymonski/NBA-Plus-Minus-Investigation | 0 | none | 2026-08-09 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| lobsterjay/NBA-PAR-Predictor | 1 | none | 2023-04-11 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| loganleewall/arbitrage-model | 0 | none | 2026-01-21 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| M1lkJohn5on/AI-Sports-Analytics | 0 | none | 2026-12-22 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| madram1423/NBA_betting_model | 1 | none | 2023-12-12 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| mikey2lee/NBA-Python-ML | 0 | none | 2026-02-04 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| mmyoung77/betModel | 2 | none | 2024-04-17 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Mykeil-tzul/nba-player-predictor | 0 | none | 2026-11-15 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| n1ops/nba-betting-predictor | 0 | none | 2026-02-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| NawalCode/nba-predictor | 0 | none | 2026-04-12 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| nicolai-mage/NBA-Projection-Model | 0 | none | 2026-05-15 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| NotDvaid/nba-player-predictor | 0 | none | 2026-04-18 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| psar0006/NBA_Models | 0 | none | 2026-11-12 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| rigdenpl/PayPlay_Insights | 0 | none | 2023-01-30 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| rissicay/nba-betting-model | 0 | none | 2026-05-17 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| rohan-r-kulkarni/NBA_trade_sense | 0 | none | 2023-12-24 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| shefalikhera/NBA-Player-Performance-Prediction | 0 | none | 2025-02-01 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| TanayB1741/sportsbetting | 2 | none | 2026-11-23 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| vihaannalluri-cyber/nba-player-stat-model | 0 | none | 2026-07-27 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| VinceDiR/Prop_Betting_Regression_Project | 15 | Apache-2.0 | 2022-04-05 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| Yeabs81/nba-prop-analytics-shiny | 0 | none | 2026-12-14 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| yuri10101042/ProjetoApostas | 0 | MIT | 2026-07-28 | Not inspected; rejected on description (hobby or generic points/rebounds/assists tool; no walk-forward, market-baseline or log-loss/Brier evidence in the description). |
| bgoldman22-code/RRMODEL | 1 | none | 2026-12-28 | code-search hit (scripts/nba/phase38_quick_assists_classifier.py; docs/NBA_PHASE3.6_ARCHITECTURE.md). Metadata only. No license, no description. LEAD for next sweep. |
| mopsha/betlab-portfolio | 0 | none | 2026-11-09 | code-search hit (src/betlab/models/player_nba.py). Metadata only. No license. Describes CLV grading. LEAD for next sweep. |
| Skiru/bet | 1 | none | 2026-12-25 | code-search hit (docs/sofa/evidence/nba_player_model_2026-10-26/calib.py). Metadata only. No license. LEAD for next sweep. |
| mokeyzz1/nba-betting-ai | 1 | none | 2026-08-11 | code-search hit (build_enhanced_assists_system.py). Metadata only. No license. Unknown quality. |
| alandominguez92/AIMPLIFIED | 0 | none | 2026-12-26 | code-search hit (tools/nba-market-backtest.md). Metadata only. No license. |
| hacksumn/NBA-Prop-Maker | 1 | none | 2026-12-09 | code-search hit (run_daily.py). Description claims 54.4% win rate and +3.88% ROI (flattering metrics, claim only). No license. Not inspected. |
| NickAltstein/Propstein | 1 | Apache-2.0 | 2026-12-28 | INSPECTED (README + metadata). Apache-2.0. Pass. Receiving-props (NFL) pricing terminal and hash-chained ledger; NBA content seen only as paths from code search; no assists model evidence read. |

## Code-search hits not otherwise inventoried (repo and path only; never opened)

thelabpicks/thelab (NBA.md); ethanlee1276/App (docs/NBA_PARITY.md, docs/WNBA_LAB.md); anthony-mccrovitz/Overlay (src/data/nba_props.py); cameronlaxton/Omega (prompts/daily/nba_daily.md); Mustafa-ibrar-prog/model-room (docs/models/nba-props.md); williamtong21-netizen/nfl-edge-board (nba_model.py); iamjpescobar/honestygfymodel (app/engines/nba_doubles.py, nba_quarters.py, nba_model.py, nba_sim.py); Gloreti03/BagChaserBot-for-Polymarket (brier_score.py); osarayrah/NBA-Predictor; tdfarrell/betting-research (scripts/nba_props.py); mmfoodchicks/kalshi-betting-helper; cmunch1/nba-prediction; Rodantmat/Alphadog; dlj135/nba-analytics (projections.py); lucasbhatia/SlipEdge (services/quant/analysis/uncertainty.py); mikydna/parlay; jviola1019/nba_daily_simulation (config.R); devinhanif/basketball_predictions (research/eval/llm_shadow_eval.py, docs/prereg/LLM_SHADOW_2026_27.md); DevanshDaxini/Sports-EV-Bot; LBJLincoln/nomos-nba-agent; arkndjl/website (scripts/nba_props_research.py); kyrepeak/kyre-sports-ai (WNBA assists hubs); bgoldman22-code/RRMODEL; mopsha/betlab-portfolio; niksmdmarketing/NFLFutures (research/NBA_ROLE_RATE_RULE.md); alandominguez92/AIMPLIFIED; wizard-ron17/dong-tool; rswittmann3/Polymarket (pm_edges/nba_props.py); brenticusbaked/Bee-Baked-EV-Bot; rickeyalackey89-max/Atlas (tools/calibration_trainer.py); jask04/last24hours-skill; p5Patricio/ArchetypeNBA; hacksumn/NBA-Prop-Maker; mokeyzz1/nba-betting-ai. Unrelated to NBA assists (football/Dota/AFL/FPL/protobuf hits): not listed further.

Of these, the ones worth a next-sweep look because their paths name an assists model or an eval harness: bgoldman22-code/RRMODEL, mopsha/betlab-portfolio, Skiru/bet, devinhanif/basketball_predictions (a pre-registration doc named in C2), rickeyalackey89-max/Atlas.
