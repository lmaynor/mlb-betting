# INVENTORY: MOD-04 comb (2026-12-27)

Stars, license (API field; null = no license, default copyright, ideas only) and last push are as the GitHub API reported on 2026-12-27. Descriptions are the repo's own (claims). Search results were read from the shared cached helper; repo search returns at most about 14 results.

## 1. Query record

### Repo searches (12 of 14 budgeted)

| # | Query | Results |
|---|---|---|
| 1 | nba player props brier | 0 |
| 2 | nba player props walk-forward | 14 |
| 3 | nhl blocked shots model | 0 |
| 4 | negative binomial nba props | 1 |
| 5 | nba steals blocks prediction | 1 |
| 6 | nhl shots on goal log loss | 0 |
| 7 | player props gaussian copula | 1 |
| 8 | nba rebounds negative binomial | 0 |
| 9 | nba player props calibration | 9 |
| 10 | nba props clv | 2 |
| 11 | nhl shots on goal prediction | 1 |
| 12 | nba player props xgboost | 14 |

### Code searches (4 of 4 budgeted)

| # | Query | Outcome |
|---|---|---|
| C1 | negative binomial player props | about 20 file hits; relevant: sumeetamin/nhl-engine docs/PLAYER_PROPS_MODELING.md, mostgood1/NHL-Betting docs/modeling_approach_props.md, shryesth/nba-betting-engine src/models/player_props.py, ang87505-crypto/SportsEdge docs/NBA_PLAYER_PROPS_PAPER_2026_11_07.md; rest unrelated |
| C2 | hurdle negative binomial | R packages and statistics repos only (hurdleNB, GLMMadaptive, BMAD, missingHE, r2pmml); nothing sports |
| C3 | expected calibration error nba props | noise (generic NBA docs, unrelated wordlists); no calibration-reporting repo not already seen; mopsha/betlab-portfolio, mostgood1/NBA-Betting, csmotherman/nba_player_props, halekevi/PropORACLE, jviola1019/nba_daily_simulation surfaced by path only, not opened |
| C4 | pit histogram player props | unrelated noise only (word lists, game and security repos); nothing sports-related |

Method note: a metric-term query on NHL (queries 3, 6, 8 returned zero) means public NHL blocked-shots and SOG-with-metric repos are very sparse or use other vocabulary; the plain-domain query 11 found only an xG course project. NHL coverage came through code search C1.

## 2. Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Roho9/nba-props | 0 | none | 2026-11-26 | Borrow ideas (reporting format, combo benchmark); pass as model | Honest FAILED validation vs de-vigged market with bootstrap CI; stl/blk graded; spread and market blend are inputs (doctrine flag) |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | Borrow ideas (minutes mixture, CRPS ladder); pass as model | NegBin points; blends 0.87 on market (doctrine flag); nine variants scored on one sample; gain about 0.5 percent, author says noise |
| eduardo00-fv/nba-props-model | 0 | NOASSERTION (LICENSE file in tree) | 2026-08-17 | Borrow idea (derived-mode parity); pass as model | Write-up only; in-sample Platt; no market comparison; minutes experiment shows train/serve skew |
| mega-byte2600/nflprops | 0 | MIT | 2026-12-08 | Pass; one small borrow | Gaussian copula and PIT backtest, publishes own negative result; not richer than our NFL and combos work |
| Syrreall/nba-model | 0 | none | 2026-12-10 | Pass | Honest, beaten by closing line on games; props not tested against prices |
| sumeetamin/nhl-engine | 0 | none | 2026-12-28 (API clock) | Pass | Only NHL props repo; one-season holdout, count metrics only; goals/assists/points deviance suspect; README 404 |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Pass | No strength numbers seen; model-vs-Kalshi gap display; dual-clock feature rule confirms our standard |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | Pass | AUC headline; synthetic lines from private features; code not public |
| johnshun001/nba-props | 0 | none | 2026-09-09 | Pass | Quantile ensemble with conformal intervals; MAE only; 10 players; no bets produced |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | Reject as evidence | 75.9 percent hit rate and +38 percent ROI at closing prices; bin policy selected on the scoring window; source private |

## 3. Repos triaged at README, tree or one-file level (not graded in depth; exceeds the depth cap by triage reads only)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Pass | README is a capture-only snapshot archive (Odds API open/morning/close, Kalshi, Polymarket), though the repo description says simulation model with calibration checks; capture list omits steals/blocks |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | Pass | HistGB + Gaussian CDF over rolling SD; hand-set tiers; states no backtested ROI/CLV |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | Reject | Accuracy vs 10-game-average synthetic lines; states no profit shown |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Not assessed | README fetch failed; description claims calibrated NBA/NFL props with walk-forward and Monte Carlo |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | Pass | One-line README |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Not assessed | README 404; NegBin/Poisson/NN modules and calibration/backtest files by name only |
| mostgood1/NHL-Betting | 0 | none | 2026-09-07 | Pass | One draft design doc: Poisson/NB/ZIP, PIT and Brier planned, no results |

## 4. Other repos seen in search results (not opened; reason from description only)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not opened | Isotonic calibration + EV, projection model; unopened, worth a look in a future NBA-props sweep |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Not opened | Probabilistic modeling and calibration per description; unopened |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Not opened | "Trust-aware calibration, audit-first" per description; unopened |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not opened | PrizePicks analytics platform |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not opened | EV engine, stale |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | Not opened | Point-in-time Postgres feature store; XGBoost residual model "beating a 10-g[ame average]"; unopened, same pattern as eduardo00-fv |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | Not opened | DraftKings research bot on GitHub Actions |
| LonnyCox55/MSDS696_NHLExpectedGoalPrediction | 0 | none | 2024-05-03 | Reject | Course project, xG from Avalanche play-by-play, stale |
| celova/PropMaster | 1 | MIT | 2026-03-31 | Not opened | LLM agent + XGBoost |
| hugohamynen/nba-predictor-dashboard | 1 | none | 2026-12-27 | Not opened | Paper-trading tracker, XGBoost + Polymarket |
| whodeanie/nba-prop-predictor | 1 | MIT | 2026-05-07 | Not opened | Quantile XGBoost, educational |
| krsngth22/nba-props-predictor | 0 | none | 2026-06-27 | Not opened | Pipeline + FastAPI |
| kmathewjason/NBA-Quant-Engine | 0 | none | 2026-08-20 | Not opened | XGBoost/PyTorch "trading engine" |
| alexander-lai/sports-bet-advisor | 0 | none | 2026-11-09 | Not opened | XGBoost vs lines with Kelly sizing |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | Reject | "64% win rate" headline in description; flattering metric |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | Not opened | PrizePicks ML pipeline, walk-forward claimed |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Reject | Trading bot for live NBA markets; out of scope |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | Not opened | Projection vs prop lines |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | Not opened | NBA prediction and parlay engine |
| julianthant/sports_betting | 0 | none | 2026-10-09 | Not opened | XGBoost + rules-based edge model |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | Reject | MVP predictor with "97 percent accuracy"; not props |

## 5. Surfaced by code search only (not opened)

shryesth/nba-betting-engine (src/models/player_props.py), ang87505-crypto/SportsEdge (docs/NBA_PLAYER_PROPS_PAPER_2026_11_07.md), mchen04/sports-betting-bot (docs/player-props.md), arkndjl/website (scripts/props_model.py, nba_props_research.py), joshuammerced/LiveNBAPredictionModel (backend/train_props.py), thaiv28/Prometheus, anthony-mccrovitz/Overlay (MLB props, out of scope), cbwinslow/mlb-baseball (MLB, out of scope), Treezyeasye/dailysharppicks, williamtong21-netizen/nfl-edge-board, mmfoodchicks/kalshi-betting-helper, mopsha/betlab-portfolio, mostgood1/NBA-Betting, csmotherman/nba_player_props, halekevi/PropORACLE, jviola1019/nba_daily_simulation. Candidates for a future sweep if NBA props construction ideas are wanted: shryesth/nba-betting-engine and ang87505-crypto/SportsEdge (a paper dated 2026-11-07 by path).
