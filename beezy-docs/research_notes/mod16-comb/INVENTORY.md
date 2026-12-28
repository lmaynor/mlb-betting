# Inventory: MOD-16 comb (NBA player turnovers), 2026-12-27

Star counts, licenses and push dates come from the GitHub API field via the shared helper. Verdicts are the comb's grade; "D" = inspected in depth (README/tree, plus one file where noted), "S" = seen in a result list only.

## Query record

Repo searches (12 of 14 budget):
1. nba turnovers prediction (2 results)
2. nba player turnovers (9)
3. nba turnovers brier (0)
4. player props turnovers (0)
5. nba props calibration (12)
6. nba player props walk-forward (13)
7. nba turnovers log loss (0)
8. nba prop negative binomial (1)
9. nba props CLV (2)
10. basketball turnover model (2)
11. nba player props model (20)
12. nba tov props (0)

Code searches (3 of 4 budget):
1. nba turnovers brier (20 hits, mostly generic NBA model docs)
2. player turnovers negative binomial (20 hits; one real: Wynne2/True_Prob_AI models/turnovers_model.py)
3. nba tov prop poisson (20 hits, noise)

## Repos inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Wynne2/True_Prob_AI | 1 | none | 2026-12-14 | D, pass | Only turnovers model seen (heuristic NegBin type); no evaluation; commercial app; market-anchored edges; unlicensed |
| Roho9/nba-props | 0 | none | 2026-11-26 | D, process borrow | Honest walk-forward vs de-vigged market, CIs, FAILED status, blend weight 0.0; no turnover result |
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | D, process borrow | Pre-registered null; midpoint artifact finding; no turnover model |
| johnshun001/nba-props | 0 | none | 2026-09-09 | D, pass | Honest fail-closed research; pts/reb/ast; no strength claimed |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | D, pattern lead | Capture-only price archive; no TOV market in its list |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | D, reject | ROI/hit-rate claims, gated selection, pts/ast only, source private |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | D, reject | Gaussian CDF, hit-rate backtest, hand-set thresholds, 40/60 L10 blend |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | D, pass | Points NegBin + minutes mixture, but market blend; no turnovers |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | D (tree only), pass | No README; no turnover model file |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | D (tree only), pass | 3 KB, likely stubs; no README |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | README skim, pass | XGB + PyMC pts/reb/ast vs Kalshi mid; no TOV (11th repo, over cap) |

## Repos seen, not inspected

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| erosenfeld22/NBA-Prediction-Model | 0 | none | 2025-04-20 | S, reject | Game-level classifiers |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | S, reject | HTML dump, not a model |
| Levrk/nbaSim | 2 | none | 2022-12-12 | S, reject | Game simulator, stale |
| benashkar/nba-player-stats-by-minute | 0 | none | 2026-10-30 | S, reject | Stat tracking, no model |
| favourumeh/Multiple_Linear_Regression---Predicting-Turnovers- | 0 | none | 2021-10-22 | S, reject | Student OLS on turnovers, stale |
| elysepender/PredictingBBallTurnoversUsingAge | 0 | none | 2026-11-10 | S, reject | Age-vs-turnover analysis, no probability evaluation |
| BlackFalconData-org/espn-nba-scraper | 0 | none | 2026-09-03 | S, reject | Box score scraper (data source note only) |
| RajabhishekSinghChauhan/NBA-2023-24-Data-Analysis | 0 | none | 2024-07-28 | S, reject | EDA |
| plasma6767/nba-adversity-stats | 1 | none | 2026-08-19 | S, reject | Descriptive tool |
| klaudius1D/ShootersShoot | 0 | none | 2024-03-03 | S, reject | Fantasy draft project |
| Jackson-Fogt/ou-basketball-possession-analytics | 0 | none | 2026-08-14 | S, reject | Turnover metrics in a college analytics study, no probability model |
| JaiSharma0309/Predicting-Momentum-Shifts-in-Basketball-Using-Supervised-Learning | 0 | MIT | 2026-08-03 | S, reject | Momentum shifts, not a count model |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | S, pass | Points only, XGBoost residual vs 10-game baseline |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | S, pass | NFL/NBA prop research bot, not opened |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | S, pass | Isotonic calibration + EV, props |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | S, pass | Multi-market forecasting, trust-aware calibration, not opened |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | S, pass | Probabilistic prop platform, not opened |
| yuri10101042/ProjetoApostas | 0 | MIT | 2026-07-28 | S, pass | PTS/REB/AST ensemble |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | S, pass | Prop analytics app |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | S, pass | Prop EV engine, stale |
| Syrreall/nba-model | 0 | none | 2026-12-10 | S, pass | Win prob/spread/totals/props with walk-forward; not opened (candidate for a later depth pass) |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | S, pass | Walk-forward ML pipeline; not opened |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | S, pass | NFL/NBA projections app |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | S, pass | XGBoost over/unders |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | S, reject | "64% win rate" headline; flattering metric |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | S, pass | PrizePicks ML, SHAP |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | S, reject | Trading bot, not a model study |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | S, pass | Prop projection |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | S, pass | Prediction and parlay engine |
| parlayparlor/nba-prop-prediction-model | 35 | MIT | 2024-12-20 | S, pass | Averages-based props tool, stale |
| lazarobeas/NBAProject | 10 | none | 2024-01-17 | S, pass | Prop prediction and player DB, stale |
| DanielTomaro13/Basketball-Modelling | 2 | MIT | 2026-09-21 | S, pass | Win probabilities and more; not opened |
| ejjlittle/ev-betting-model | 6 | MIT | 2025-05-09 | S, pass | +EV showcase, stale |

(The remaining items from the 20-result list of query 11 were minor, mostly zero-star, unlicensed personal prop projects; titles only, not recorded one by one.)

## Code-search hits seen, not opened

Wynne2/True_Prob_AI (opened, above); jmattingly30/betdesk (models/oddspapi/props_backtest.py); mmfoodchicks/kalshi-betting-helper (research reports on NBA validation); SilverCrocus/NBA-props-Model (research doc on props modeling best practices); halekevi/PropORACLE (scripts/train_prop_model_nba.py); Ronlewis483/market-edge-ai (train_nba_prop_neural.py); Skiru/bet (measure_feature_battery.py); sportsdataverse/sportsdataverse-py (fit_player_rate_prior.py); h-keenan/FANTASYGMLAB (player_model_v1 to v7); Treezyeasye/dailysharppicks (utils/player_props.py); alejandro-publius/nba-prop-edge-finder (README); the rest were generic NBA docs or unrelated noise (dictionary and kerning files).
