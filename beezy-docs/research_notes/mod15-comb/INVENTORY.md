# Inventory: MOD-15 comb (2026-12-27)

Helper: shared throttled cached GitHub reader. Search returns at most 20 results per query. Stars, license (API field) and last push are as reported by the helper on 2026-12-27.

## Query record

Repo searches (18 distinct; 14 was the budget, see REPORT.md):

| # | Query | Result |
|---|---|---|
| 1 | nba blocks prediction | 2 repos, both off-topic |
| 2 | nba blocks prop | 1 repo (Khavel/proplab-mcp) |
| 3 | nba player blocks model | 5 repos, none a blocks model |
| 4 | nba blocks brier | empty |
| 5 | nba blocks log loss | empty |
| 6 | nba blocks poisson | empty |
| 7 | nba blocks model | 7 repos (incl. rj7002/NBABlockProbability) |
| 8 | nba blocks over under | empty |
| 9 | nba player props calibration | 9 repos |
| 10 | nba player props walk-forward | 13 repos |
| 11 | nba player props log loss | empty |
| 12 | nba prop model brier | empty |
| 13 | nba prop calibration brier | empty |
| 14 | nba player stat negative binomial | empty |
| 15 | nba player prop distribution | 6 repos |
| 16 | nba defensive stats prediction | 3 repos, off-topic |
| 17 | nba rim protection | 2 repos, off-topic |
| 18 | nba prop betting CLV | empty |

Code searches (2): `blocks_per_game poisson nba` (Wynne2/True_Prob_AI, two files); `blk prop brier nba` (broad props repos, listed below where relevant).

Reads in depth (10 repos): metadata, README (first 4.5 to 6 kB), tree; plus nba_alpha_prop docs/model_card.md and docs/status.md; one attempted notebook read (rj7002, returned nothing).

## Repos inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Idea only | PTS/REB/AST, normal density, point-in-time clocks, Brier reports claimed; no blocks |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | Idea only | Gaussian CDF; pooled-vs-per-stat blend weight audit; hit-rate headline; no blocks |
| johnshun001/nba-props | 0 | none | 2026-09-09 | Process idea | Leakage-careful features, fail-closed gates, MAE only, calibration not fit; no blocks |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | Reject as evidence | Private source; ROI and hit-rate claims; bins selected on profit; no CLV or Brier |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Context only | Capture repo; six markets, none blocks; strength claims unverified |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Reject | No metrics seen; P/A/R focus |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Reject (no evidence) | NegBin/Poisson and calibration files exist; no README, no results visible |
| ghadfield32/context-is-not-information | 0 | none | 2026-10-02 | Reject | Own README: reproduction blocked, inputs gone |
| Khavel/proplab-mcp | 0 | MIT | 2026-12-06 | Reject | MCP client of a hosted service; "7-block" is not blocks stat |
| rj7002/NBABlockProbability | 0 | none | 2025-10-13 | Reject | Single notebook, no README; shot-level block probability, not a player count |

## Other repos seen (search results only, not inspected)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Wynne2/True_Prob_AI | 1 | none | 2026-12-14 | Not inspected | Code-search hit for blocks_per_game; metadata read only |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | Reject | MVP prediction, not props |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | Reject | Web page dump, not a model |
| jmeza44/NBA-Logistic-Regression-Model | 0 | none | 2021-06-30 | Reject | Game outcome |
| gabrielotoole/nba-wingspan-ml | 0 | none | 2026-12-18 | Reject | Wingspan vs performance study, not a props model |
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | Reject | Single-player double-double classifier |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not inspected | Isotonic calibration plus EV, props generic |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Not inspected | Probabilistic modeling plus calibration, no stat list seen |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not inspected | PrizePicks tool |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not inspected | EV engine with matchup analysis |
| Syrreall/nba-model | 0 | none | 2026-12-10 | Not inspected | Game lines plus props, walk-forward claimed |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | Not inspected | Walk-forward claimed |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | Not inspected | NFL/NBA projections MVP |
| Roho9/nba-props | 0 | none | 2026-11-26 | Not inspected | Minutes x rate dashboard |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | Not inspected | XGBoost over/under |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Not inspected | NBA/NFL walk-forward claimed |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | Not inspected | Leads with a win-rate claim |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | Not inspected | PrizePicks ML pipeline |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Not inspected | Trading bot |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | Not inspected | Props vs lines |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | Not inspected | Prediction and parlay engine |
| ethanwchen/nba-prop-farmer | 6 | none | 2023-04-13 | Not inspected | Discord bot, linear regression |
| RShah555/nba-points-predictor | 0 | none | 2026-11-19 | Not inspected | Points only |
| iggym21/EdgeIQ | 0 | none | 2026-04-14 | Not inspected | Prop analysis tool |
| muyangye/NBA_Prediction | 4 | MIT | 2022-05-15 | Reject | Game outcome |
| mihirsab/nba_lineups_prediction | 0 | none | 2025-01-07 | Reject | Lineup analysis |
| LukaBoban/nba-analytics-app | 0 | MIT | 2026-06-09 | Reject | Streamlit app |
| altschm1/rim-protection | 0 | none | 2021-09-19 | Reject | Rim protection stat scraper |
| yashwantsathish/Rim-Protection-Analysis | 0 | none | 2023-09-07 | Reject | Descriptive rim-protection measure, no prediction |

Code-search hits seen but not followed: anthony-mccrovitz/Overlay, WalrusQuant/wnba-props, omkarganda/NBA_Stats_Prediction, mmfoodchicks/kalshi-betting-helper, Rodantmat/Alphadog, iamjpescobar/honestygfymodel, danmikel1/nba, joshuammerced/LiveNBAPredictionModel (stars, license and push dates not retrieved).
