# INVENTORY: MOD-29 comb (NBA player blocks), 2026-12-27

All queries through the shared throttled cached helper (comb_gh.py). Read-only. Stars, license, last push are the helper's API fields at time of query. "Depth" means README and tree and/or named files were read.

## Query record

Repo searches (13):
1. nba blocks prediction
2. nba player blocks model
3. nba blocks props
4. nba player props brier (no results)
5. nba player props calibration
6. nba props walk-forward
7. nba prop model CLV
8. negative binomial nba
9. nba props log loss (no results)
10. nba player props model
11. basketball blocks poisson (no results)
12. nba minutes model props
13. nba prop betting

Code searches (3):
1. player_blocks negative binomial nba (20 hits; the only on-topic one was emets393/new-wagerproof, the rest noise or unrelated)
2. blk_per_min nba prop brier (1 hit, unrelated: gregoryharper84-ship-it/WOW-Dashboard test file, not inspected)
3. nba blocks over under calibration (no results)

File reads on one repo: emets393/new-wagerproof `research/bball-odds/nba_props_count_model.py`, `NBA_PROPS_COUNT_BRIEF.md`, head of `nba_props_model.py`.

## Repos inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| emets393/new-wagerproof | 0 | none | 2026-12-28 | Process borrow only; no model | Prices blocks with Poisson/NB/empirical count shapes, graded vs blind-under at T-60; no blocks edge; market columns probably in features (inferred); no license |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | Corroboration; baseline idea | Points NB + minutes mixture + market blend; tiny self-selected gain, says so; blends with market; no license |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | Reject | 75.9% hit rate, bin policy and gate tuned on own backtest, source private, no baseline |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Reject | 93% hit rate on an already-inspected season, no market comparison; MIT but nothing for blocks |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | Reject | Hit-rate headline, Gaussian for counts, no market history yet |
| johnshun001/nba-props | 0 | none | 2026-09-09 | Reject | MAE only, one day of odds, no calibration; good fail-closed process (already ours) |
| Syrreall/nba-model | 0 | none | 2026-12-10 | Reject | Honest null on games vs closing line; props untested vs prop prices; no blocks |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Reject | Pts/reb/ast, XGBoost + PyMC, no bets or EV claims; Brier numbers not visible in README |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Reject | Raw odds/Kalshi/Polymarket capture, no blocks market, not a model |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | Reject | Points only, MAE, normal approximation |

## Repos seen by metadata only (rejected on description)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Reject | README 404 via helper; 3 KB repo; description only |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Reject | README 404; description claims calibrated NBA/NFL walk-forward; not verifiable |
| Khavel/proplab-mcp | 0 | MIT | 2026-12-06 | Reject | "7-block model" is scoring blocks, not the blocks stat; MCP server |
| gabrielotoole/nba-wingspan-ml | 0 | none | 2026-12-18 | Reject | Wingspan vs performance study, not a props pricer (possible rim-exposure feature curiosity only) |
| ghadfield32/context-is-not-information | 0 | none | 2026-10-02 | Reject | Daily/transition signals in player forecasting; not inspected |
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | Reject | One player, double-double |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | Reject | MVP prediction |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | Reject | HTML page |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Reject | Isotonic calibration + EV on projections; not inspected |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Reject | Multi-market engine "trust-aware calibration"; not inspected |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Reject | PrizePicks tool |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Reject | EV engine, stale |
| Roho9/nba-props | 0 | none | 2026-11-26 | Reject | Minutes x rate dashboard; not inspected (minutes x rate is our structure; worth a look in a later sweep) |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | Reject | Walk-forward ML pipeline; not inspected |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | Reject | NFL/NBA MVP |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | Reject | XGBoost o/u, walk-forward; not inspected |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | Reject | "64% win rate" headline |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | Reject | PrizePicks |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Reject | Trading bot, game markets |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | Reject | Not inspected |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | Reject | Game/parlay engine |
| TanayB1741/sportsbetting | 2 | none | 2026-11-23 | Reject | A Claude skill estimating prop probabilities; not inspected |
| mpearl1020/NBA-Dunk-Modeling | 0 | none | 2023-02-26 | Reject | Dunk counts with time series; old |
| reese3928/NBAMSeq | 2 | none | 2020-10-28 | Reject | Negative binomial for RNA-seq (name collision) |
| parlayparlor/nba-prop-prediction-model | 35 | MIT | 2024-12-20 | Reject | Averages-based projections |
| lazarobeas/NBAProject | 10 | none | 2024-01-17 | Reject | Averages |
| Other generic prop repos from search 10 and 13 (mmyoung77/betModel, dilligak2362/Nba_Player_NextGame_Prizepicks_Model, sameoldmason/props-model-engine, SilverCrocus/nba-player-props-model, SidSub1041/NBA-Player-Prop-Model, BSmoove50/NBA-prop-model, mroditall2x/NBA-Model-, joshdspotify96-jpg/plus-ev-model, peyton2407-maker/nba-pj-model, ZippytheZipper/NBA-Player-Prop-Prediction-Model, DanielTomaro13/Basketball-Modelling (MIT), Ljw2101/propedge-nba, Zdanekk/nba-player-props-model, ejjlittle/ev-betting-model (MIT), loganleewall/arbitrage-model, JoshXPart/nba-player-prop-model, kennedyedwards2/nba-props-model, matthew-hoty/nba-player-prop-analysis-shiny, VinceDiR/Prop_Betting_Regression_Project (Apache-2.0), DevanshDaxini/Sports-EV-Bot, WFord26/BetTrack (MIT), potternate/PropBet (MIT), mark-war/nba-agent-2025, snandyala13/AIBall, wtvar/prophunter, nihalafs11/StatsPicksNBA, Keller9912/NBA_Prop_Better (MIT), jacoblowell/NBA_Props_B (GPL-3.0), backironanalytics/DDS, Rayjiao123/nba-opinion-lab, kpundhir/Prop-Model, Eijchiro/bettorvision, aadi-shah26/nba-prop-bet, jomago04/NBA-AI-Prop-Bet-Analyzer, SahilChhina/nba-bets-dashboard, TanayB1741/sportsbetting) | 0 to 35 | mostly none | 2021 to 2026 | Reject | Seen by name and description only; none reports blocks or de-vigged market grading in the description |

## Code-search hits seen (not inspected except new-wagerproof)

alandominguez92/AIMPLIFIED (tools/nba-market-backtest.md), Rodantmat/Alphadog (several files), KammartA1/NBA-PRA-APP (nba_engine.py), SamBamCH/ivan (nba projection market.py), GoSteelers88/sports-betting-trends (stat_models.py), rikko1012/grader (markets.py), rshah34/tipsheet (props.py), Absinthe-007/DK-Research-Bot (statboard.py), Ronlewis483/market-edge-ai, plus unrelated results (arxiv math papers, customer feeds, Skiru/bet) and our own repo (lmaynor/mlb-betting, ignored). A later sweep could inspect SamBamCH/ivan, rshah34/tipsheet and KammartA1/NBA-PRA-APP, which surfaced on the negative-binomial block-count query.
