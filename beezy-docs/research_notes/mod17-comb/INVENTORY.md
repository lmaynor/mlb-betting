# Inventory: MOD-17 comb (NBA double-double and triple-double), 2026-12-27

Read-only GitHub helper only. Stars, license and last push are the GitHub API fields as returned on 2026-12-27 (license "none" means no license field, so default copyright: ideas only). "Depth" is D for inspected in depth (README and tree or named file), M for metadata and tree or description only.

## Query record

Repo searches (14):
1. nba triple double prediction
2. nba double double model
3. triple double brier (empty)
4. double double log loss (off-domain results only)
5. nba triple-double probability (empty)
6. nba prop calibration
7. nba player props walk-forward
8. nba stat copula
9. double double prediction (off-domain results only)
10. nba sgp copula (empty)
11. nba triple double props (empty)
12. player props joint distribution (empty)
13. nba monte carlo props
14. nba double-double props

Code searches (4):
1. triple double probability nba brier
2. double double probability copula (off-domain: copula libraries and wiki pages only)
3. nba props calibration ECE
4. nba props walk-forward CLV

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| carlo88uy/NBA-Triple-Double-Prediction | 0 | MIT | 2025-12-15 | D | reject | TD classifier on F1 and ROC with undersampling and threshold tuning; no calibration, Brier or market. |
| timop26/triple-double-predictor | 0 | none | 2025-12-24 | D (tree, description) | reject | In-game TD model per description; README 404; no evaluation visible. |
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | M | reject | One-player DD logistic regression in R (description); README 404; GPL anyway. |
| igfox/AdvantageOfDoubling | 27 | none | 2018-03-08 | M | reject | Off-domain (deep RL doubling, not NBA DD). |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | D | no borrow | Daily capture of NBA prop lines and Kalshi/Polymarket prices plus large EDA catalog; no DD/TD markets captured; active. |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | D | reject | Market calibrator, edge scorer and CLV layers in file names (doctrine flag); P/R/A only. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | D | process borrow B2 | P/R/A with XGBoost plus PyMC; honest "gap, not edge"; point-in-time clock rule. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | D | process borrow B3 | Distributional P/R/A forecasts; fail-closed NOT_READY gates; only MAE reported; calibration not fit. |
| eduardo00-fv/nba-props-model | 0 | NOASSERTION | 2026-08-17 | D | process borrow B1 | Write-up only; Platt calibration with in-sample caveat stated; minutes-leak experiment; P/R/A/3PM only. |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 | D (one doc) | reject | MLB workers repo with long NBA DFS notes; market term in probability chain; no DD/TD model. |
| KammartA1/NBA-PRA-APP | 0 | none | 2026-06-08 | D | reject | PRA-sum DFS engine, simulation and Kelly; no published held-out scores at README level. |
| nifabulous/player-stat-app | 0 | none | 2026-12-26 | D | reject (unconfirmed copula claim) | Description mentions SGM copula; README and tree show no copula file. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | M | reject | P/R/A distribution engine (Poisson, negative binomial, ensemble); README 404; has calibration and backtest files but no DD/TD. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | M | reject | Calibrated NBA and NFL props with walk-forward per description; README 404; no DD/TD shown. |
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | M (description) | not opened | Pre-registered study of Kalshi NFL and NBA prop pricing; worth a look by a market-pricing comb, not a DD/TD model. |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | M | not opened | P/R/A probabilistic platform per description. |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | M | not opened | Prop projection with isotonic calibration and EV per description. |
| yuri10101042/ProjetoApostas | 0 | MIT | 2026-07-28 | M | not opened | P/R/A ensemble with calibrated P(over). |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | M | not opened | PrizePicks analytics. |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | M | not opened | Gradient-boosted per-stat props, 7 seasons. |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | M | not opened | EV engine. |
| Syrreall/nba-model | 0 | none | 2026-12-10 | M | not opened | Win probability, spreads, totals and props with walk-forward per description. |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | M | not opened | Walk-forward props pipeline per description. |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | M | not opened | NFL/NBA projections, edge and parlay engine. |
| Roho9/nba-props | 0 | none | 2026-11-26 | M | not opened | Minutes x rate forecasting with uncertainty. |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | M | not opened | Methodology write-up with walk-forward results per description. |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | M | not opened | XGBoost over/unders. |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | M | not opened | "64% win rate" headline in description (hit-rate claim). |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | M | not opened | PrizePicks pipeline. |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | M | not opened | Kalshi trading bot. |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | M | not opened | Player vs prop-line projections. |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | M | not opened | Prediction and parlay engine. |
| ArkoSamad11/Monte-Carlo-NBA-Prop-Pricing-Engine | 0 | MIT | 2026-09-02 | M | not opened | Implied volatility of props. |
| spon7ge/heatcheck | 0 | none | 2026-05-17 | M | not opened | MCMC simulator for points props. |
| PatrickCoop12/hoop_mc | 0 | none | 2026-08-24 | M | not opened | Monte Carlo prop simulator. |
| hdiajs41-svg/edgepulse-sport-analytics | 0 | none | 2026-12-11 | M | not opened | Football and NBA predictions with Monte Carlo. |
| freshened/nba-prop-analytics | 3 | MIT | 2024-12-24 | M | not opened | Fetch and analyze toolset. |
| gsakul21/nba-parlay-generator | 0 | none | 2026-06-02 | M | not opened | Parlay optimizer with Monte Carlo. |
| pranavcheedalla/propsim and huntersenseirope/csufoz | 1 / 0 | none | 2026-09-20 / 2026-12-26 | M | not opened | Same description (C++ Monte Carlo engine, NBA props); csufoz looks like a copy of propsim. |
| grantalope/sharksnip-open-sports-mcp | 1 | MIT | 2026-12-11 | M | not opened | Sports analytics MCP server. |
| SCUS3/scuseBET | 0 | none | 2026-12-27 | M | not opened | NBA prop records (FanDuel) screener; returned by the "nba double-double props" query. |
| lenoirmath122-dev/nba-pronos, danmikel1/nba, jcastro091/sharpssignal, csmotherman/nba_player_props, thelabpicks/thelab, mopsha/betlab-portfolio, SamBamCH/ivan, Anindith-Ram/NBA-Player-Prop-Analyst, aditya0si/vibe-odds, kjsvbshk/Tesis, devinhanif/basketball_predictions, rrmcinty/sportline | n/a | n/a | n/a | M (path hit only) | not opened | Code-search path hits (NBA docs or scripts); stars, license and push date not fetched. |

Off-domain and noise hits (not NBA): ThermoMPNN-D, Double-Top-and-Bottom, DSformer, Double-AI-Bot, Double-Prong-Occupancy, lottery and pendulum repos, Lossledger, stdlib log-gradient, and copula library repos (vinecopulib/rvinecopulib, tnagler/VineCopula, r-forge/copula, robbyjo/JDistlib, microprediction/precise, mynl/aggregate). Of these, only the copula libraries are even tangentially relevant to our t-copula construction, and we already run our own implementation.
