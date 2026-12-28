# Inventory: MOD-46 (nba-points-thick) comb, 2026-12-27

Stars, license (GitHub API SPDX field; none = default copyright) and last push are as the API reported on the comb date. "Depth" says how far I read: D = in depth (README plus tree or named files), S = description-level only (search result line, not opened).

## Query record

Repo searches (12 of 14 budgeted), run through the shared helper (20 results per query; result counts below are approximate):

1. nba player points prop (20 results)
2. nba points prop brier (0 results)
3. nba player props calibration (9 results)
4. nba prop log loss (0)
5. nba player points negative binomial (0)
6. nba minutes distribution points (0)
7. nba props walk-forward (13)
8. nba player prop CLV (2)
9. nba prop betting model (20)
10. nba points over under model (7)
11. nba player props expected value (6)
12. nba points prop ECE (0)

Code searches (2 of 4 budgeted):

1. negative binomial player points minutes nba (20 results, mostly NBA points files; one decisive hit, niksmdmarketing/NFLFutures research notes)
2. nba props log_loss calibration slope walk-forward (20 hits, listed at the end)

Depth reads (named files): niksmdmarketing/NFLFutures research/NBA_POINTS_DISPERSION_RULE.md and research/NBA_ROLE_RATE_RULE.md; seantanger/nba-props-research workspace/REPORT.md; Roho9/nba-props docs/VALIDATION_RESULTS.md; merrittocratic/nba-props docs/decisions.md; trees of RonTonPeso/nba_alpha_prop and merrittocratic/nba-props.

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| niksmdmarketing/NFLFutures | 0 | none | 2026-12-28 | D | BORROW (ideas) | NB points with minutes, pre-registered walk-forward 2022-2026, mean-dependent dispersion test, role-rate null; no market comparison seen |
| seantanger/nba-props-research | 0 | none | 2026-11-05 | D | BORROW (process) | Pre-registered holdout, ~150 variants disclosed, NB log loss 0.6988 vs book 0.6854; rule is market-anchored (doctrine-incompatible as model) |
| Roho9/nba-props | 0 | none | 2026-11-26 | D | BORROW (diagnostics) | Honest FAILED validation vs no-vig market; raw log loss 0.7161, slope 0.1498, blend weight to 0; 3 weeks, one book |
| Syrreall/nba-model | 0 | none | 2026-12-10 | D | PASS | Game model loses to closing line (0.634 vs 0.619); props not tested against prices |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | D | PASS | XGBoost + PyMC + lineup shifts vs Kalshi mid, no edge claims; results docs not opened |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | D | PASS | ZINB points, Brier on synthetic thresholds; 93% hit rate at an 85% gate on an inspected season, self-labelled not forward |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | D | PASS | MAE-only grade, normal probabilities, no price comparison; residual-over-baseline framing is an untested idea |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | D | NOT A MODEL | Capture tool: open/morning/close and intraday snapshots, credit guard; process reference |
| johnshun001/nba-props | 0 | none | 2026-09-09 | D | PASS | Pipeline NOT_READY (one day of odds, ten players); no strength evidence |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | D | REJECT | Private source; hit rate 75.9% and +38% ROI on a policy tuned on the same window; no log loss vs market |

## Repos seen, description level only or metadata only

Metadata or README-top only (not graded in depth):

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | README top | PASS | Game-prop focus (power ratings), player props a separate GBM pipeline; no price-graded evidence seen |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | meta (README 404) | PASS | 3 KB stub |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | meta (README 404) | PASS | Calibrated walk-forward claim in description; not readable |

Description-level only (from search result lines; none opened; classified by description, so verdicts are provisional):

| Repo | Stars | License | Last push | Note |
|---|---|---|---|---|
| ulazimo/nba_props | 0 | none | 2026-03-10 | points predictor, small |
| kennedyedwards2/nba-props-model | 0 | none | 2026-06-10 | learning project |
| cecilrolle16/nba-player-props-agent | 0 | none | 2026-12-03 | in-development foundation |
| Anindith-Ram/NBA-Player-Prop-Analyst | 0 | MIT | 2026-01-13 | hybrid ML + LLM |
| RShah555/nba-points-predictor | 0 | none | 2026-11-19 | LightGBM + calibrated distributions, injury-aware; worth a look in a later sweep |
| addisonsans/nba-prop-lakehouse | 0 | none | 2026-10-25 | lakehouse points props vs lines |
| spon7ge/heatcheck | 0 | none | 2026-05-17 | MCMC points simulator |
| shannoj/nba_props_project | 0 | none | 2026-12-27 | paper-trading experiment; worth a look in a later sweep |
| devlincorrigan/nba-props-threshold-app | 0 | none | 2026-04-29 | two-stage pipeline |
| Deanomite1967/Top_NBA_Prop_Lines | 0 | none | 2025-11-28 | last-10 view |
| EdgarParra565/player-performance-forecaster | 1 | none | 2026-12-08 | probabilistic points forecasts, EV; worth a look in a later sweep |
| bwa6/NBA_2021_playoff_prop_predictions | 1 | MIT | 2021-07-23 | stale |
| richardrhanly-us/NBA_Player_Performance_Data_Pipeline | 0 | none | 2026-09-15 | ML app |
| Edel-bit/nba-prop-predictor | 0 | none | 2026-12-21 | XGBoost, leakage fixes, held-out season; worth a look in a later sweep |
| Aleric3/propquant | 0 | none | 2026-12-04 | reproducible eval, baselines, playing-time; worth a look in a later sweep |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | Flask API, stale |
| JadenNguyen-Dev/nba-evaluator | 0 | NOASSERTION | 2026-10-15 | calculator |
| jam2miller/Betting_Algorithm | 0 | none | 2024-12-21 | stale |
| Yeabs81/nba-prop-analytics-shiny | 0 | none | 2026-12-14 | R Shiny |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | isotonic calibration + EV |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | trust-aware calibration |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | PrizePicks |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | EV engine |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | walk-forward, advanced stats |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | NFL/NBA MVP |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | XGBoost, walk-forward |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | "64% win rate" headline: flattering metric |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | PrizePicks |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Kalshi bot |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | projections vs lines |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | parlay engine |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | NFL/NBA DK research on Actions |
| DevanshDaxini/Sports-EV-Bot | 18 | none | 2026-05-26 | XGBoost + FanDuel + PrizePicks; market inputs |
| VinceDiR/Prop_Betting_Regression_Project | 15 | Apache-2.0 | 2022-04-05 | stale |
| ejjlittle/ev-betting-model | 6 | MIT | 2025-05-09 | personal +EV |
| mmyoung77/betModel | 2 | none | 2024-04-17 | stale |
| kpundhir/Prop-Model | 5 | none | 2025-08-02 | mispriced lines pipeline |
| aadi-shah26/nba-prop-bet | 0 | none | 2026-12-08 | nba betting model |
| daniel-aifullstack/sports-betting-system | 2 | none | 2026-08-02 | duplicate-description of Sports-EV-Bot |
| loganleewall/arbitrage-model | 0 | none | 2026-01-21 | arbitrage scripts |
| ladams1204/SportsBookEdge | 0 | none | 2026-04-19 | NBA and NHL props |
| J-Nguyeners/NBA-Model | 0 | none | 2025-03-27 | stale |
| madram1423/NBA_betting_model | 1 | none | 2023-12-12 | stale |
| DanielTomaro13/Basketball-Modelling | 2 | MIT | 2026-09-21 | NBA/NBL/WNBA full market |
| rissicay/nba-betting-model | 0 | none | 2026-05-17 | platform |
| DMO-CS/ParlayML | 0 | none | 2025-12-08 | ML props |
| anshs527/nba-betting-model | 1 | none | 2026-01-14 | statistical modeling |
| akronnie55/NBA-Betting-Analyzer | 0 | none | 2026-12-15 | Flask analyzer |
| n1ops/nba-betting-predictor | 0 | none | 2026-02-08 | serverless |
| davidmaemoto/CS229-Rebound-ML-Project | 1 | MIT | 2024-12-10 | rebounds, off-market for this row |
| djswag15/PropPulse | 0 | none | 2026-02-16 | "109% ROI" headline: flattering metric |
| theodorictran/NBA_OVER_UNDER_TOTAL | 0 | none | 2025-10-08 | team totals, off-market |
| EMugerli/nba-points-model | 0 | none | 2025-10-23 | player over/under threshold |
| currymaster80/NBA-Over-Under | 0 | none | 2026-11-24 | game totals, off-market |
| phixzas/-NBA-Total-Predictor | 1 | MIT | 2026-12-23 | game totals, off-market |
| ghumanr/NBA-Predication-Project | 0 | none | 2026-03-01 | points estimate project |
| TanayB1741/sportsbetting | 2 | none | 2026-11-23 | Claude skill for prop probability |
| derek-johns/nba-prop-ev-tool | 0 | none | 2026-01-13 | Excel/Python EV tool |
| GaniyuAre1/Ganiyu-NBA-Betting-Intelligence-System | 0 | none | 2025-10-27 | automated system |
| seanj2508/SportsBetPredictor | 0 | none | 2026-08-14 | PyTorch NBA/WNBA |

Code-search hits (file paths only, not opened apart from niks): mopsha/betlab-portfolio (src/betlab/models/player_nba.py), wizard-ron17/dong-tool (research/nba_points.py), jmattingly30/betdesk (models/nba-player/model.py), thelabpicks/thelab, williamtong21-netizen/nfl-edge-board, iamjpescobar/honestygfymodel, bgoldman22-code/RRMODEL, jhastings843/fantasy-hub, rswittmann3/Polymarket, Rodantmat/Alphadog, mmfoodchicks/kalshi-betting-helper, cushplayerprops/cush-data, kaxap/arl. Candidates for a later sweep if MOD-46 v2 goes ahead: mopsha/betlab-portfolio, wizard-ron17/dong-tool, bgoldman22-code/RRMODEL (NBA phase architecture docs), jmattingly30/betdesk.

Code search 2 hits (paths only, none opened; research-note and audit files that a later sweep could read first): SilverCrocus/NBA-props-Model (research/nba_props_modeling_best_practices.md), Dev26x/sport_prediction_model_starter (NBA_Model_Experiment_Register.csv), devinhanif/basketball_predictions (docs/prereg/LINE_CAL_LIVE.md, a pre-registration), Hijodeagua/Can-Tre-Beat-Vegas, cgrove-alt/NBA-BETS, bighauss/Sportsedge, Vc9002/model-prediction, Rodantmat/Alphadog, jeffbrokaw/brokaw-bets, and a handful of unrelated hits. None graded.
