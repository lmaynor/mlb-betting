# Inventory - MOD-14 comb (NBA steals prop model), 2026-12-27

Stars, license and last push are from the helper's search or repo metadata on 2026-12-27 (license "none" = no license field, default copyright, ideas only). "Depth" = metadata plus README plus tree, plus named files where noted; "skim" = README read only; "meta" = search-result line only.

## Query record

Repo searches (12 of 14 budget):
1. nba steals prediction
2. nba steals model
3. nba steals brier (0 results)
4. nba player props calibration
5. nba player props walk-forward
6. nba steals poisson (0 results)
7. nba steals log loss (0 results)
8. nba prop betting model
9. nba props CLV
10. nba steals blocks prediction
11. basketball steals count model (0 results)
12. nba props negative binomial

Code searches (3 of 4 budget):
1. player_steals nba
2. steals poisson nba player
3. steals_per_36 nba model

Other calls: README and tree reads for the repos below, repo metadata for the three whose search lines lacked it, and short file reads: Keyvaniath/bpleone-betting python/nba_player_steals_alt.py; sportsdataverse-py tools/models/nba_prediction/fit_player_rate_prior.py, sportsdataverse/nba/nba_player_props.py, sportsdataverse/nba/nba_prediction_constants.py (constants comment block); jmattingly30/betdesk models/nba-player/README.md; letonny docs/milestone4-results.md; RonTonPeso docs/results/m5-xgb.md.

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | depth | BORROW (construction, measurement, protocol) | Only steals-specific fitted constants: var/mean 1.057, k = 320 pseudo-minutes (largest of nine stats), pre-registered held-out CRPS check; no market comparison |
| anthony-mccrovitz/Overlay | 0 | none | 2026-12-25 | depth | BORROW (process only) | EV-vs-close gate with 15-distinct-day independence check, invariants as tests; no steals evaluation |
| DevanshDaxini/Sports-EV-Bot | 18 | none | 2026-05-26 | depth | PASS (datapoint) | Claims steals R^2 0.021 (lowest of its 21 models); directional accuracy is flattering; blends FanDuel/PrizePicks (doctrine flag) |
| jmattingly30/betdesk | 0 | none | 2026-12-28 | depth | PASS (ideas only) | NB steals model with minutes mixture and temperature calibration; uses implied team total and spread as inputs (doctrine flag); only market test is 2023 threes |
| Keyvaniath/bpleone-betting | 0 | none | 2026-12-28 | depth | PASS (negative example) | Normal CDF at half-lines with default sigma 0.85 for steals alt market; no evaluation |
| seantanger/nba-props-research | 0 | none | 2026-11-05 | depth | PASS (process reference) | Pre-registered holdout, null result stated up front; no steals |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | depth | PASS | PTS/REB/AST/3PM only; Brier on reused test data; selection hit rates flattering |
| Syrreall/nba-model | 0 | none | 2026-12-10 | depth | PASS | Own result: worse than closing line; props PTS/REB/AST only, untested vs prices |
| johnshun001/nba-props | 0 | none | 2026-09-09 | depth | PASS | PTS/REB/AST MAE only, no calibration fitted, NOT_READY gating |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | depth | PASS | PTS/REB/AST; Brier vs Kalshi mid with Normal band; no steals |

## Repos seen at skim or meta level

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | skim | PASS | Source private; claims 75.9 percent hit rate, +38 percent ROI on policy-passed wagers (flattering metrics, selected bins); PTS/AST only |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | skim | PASS (data capture) | Raw snapshot capture of prop lines and Kalshi/Polymarket prices; no model; markets PTS/REB/AST/3PM combos, no steals; possible harness idea for line capture only |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | skim | PASS | Game and PTS/REB/AST props; Brier blend audit and CLV reports present; no steals |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | skim | PASS | Report-oriented engine, trust-weighted calibration; no evaluation numbers found |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | skim | PASS | NB points model blended with de-vigged market (doctrine-incompatible); tiny gain over market log loss 0.68990 vs 0.69237 on 631 lines (claim); points only |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | skim | PASS | Points only; CLV tracker; no strength numbers seen |
| DanielTomaro13/Basketball-Modelling | 2 | MIT | 2026-09-21 | skim | PASS | Team win probability and a props book; walk-forward log loss/Brier for games; no steals; Actions paused |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | skim | PASS | Market anchoring formula final = w*model + (1-w)*market (doctrine-incompatible); says flagged plays have not beaten DK margin |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | meta + tree | PASS | README unavailable; description is points-style pricing engine; no steals evidence seen |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | meta + tree | PASS | README unavailable; NBA and NFL model-vs-lines backtests; no steals evidence seen |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | meta | PASS | Points projection, isotonic calibration |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | meta | PASS | Walk-forward claim; no steals evidence in description |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | meta | PASS | NFL/NBA projection platform |
| Roho9/nba-props | 0 | none | 2026-11-26 | meta | PASS | Minutes x rate dashboard; no steals evidence |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | meta | PASS | XGBoost over/under walk-forward; no steals evidence |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | meta | PASS | "64% win rate" headline: flattering metric |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | meta | PASS | PrizePicks ML pipeline |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba, TarunKrishnan6/Apex_Court, pstep03/nba-prop-model | 0 | none | 2026 | meta | PASS | Betting bots or parlay engines; no steals strength evidence in description |
| djswag15/PropPulse, qacepicks/PropPulse-v1.3 | 0 | none | 2025-26 | meta | PASS | Win-rate and ROI headlines only |
| daniel-aifullstack/sports-betting-system | 2 | none | 2026-08-02 | meta | PASS | Same description as Sports-EV-Bot |
| GoSteelers88/sports-betting-trends, big-main/chalkpicks-pro, derekj987/Stat-Seer, auroradan/PrizePicks-Prop-Finder, jdesai22/sports-betting-analytics, mattleonard16/nflalgorithm | - | - | - | code-search hit only | PASS | Surfaced by the "player_steals" code search as odds scrapers or prop-grading code; no steals model evaluation. Stat-Seer README skimmed: NFL |
| steveo1287/SharkEdge | - | - | - | code-search hit only | PASS | NBA player stat projection in TypeScript; not read |
| pregan716/nba-agent | - | - | - | code-search hit only | PASS | Minutes model system files; not read; minutes is not this row |
| SamHo33/NBA, SamHo33/nba-draft-analysis, Sameer-13/Predicting-Career-Longevity-for-NBA-Rookies, LiamSzymonski/NBA-Plus-Minus-Investigation, arjun37602/NBA_Prediction, tejaspd/NBA-Rookie-Prediction-, dhruvubh/JordanPooleLogisticRegression, vyabor/Does-a-Basketball-Player-in-his-prime-Play-More-Than-Others-, SplashCodeNomad/stat-lock-vibe | 0 | mixed | various | meta | REJECT | "steals" matched draft-steals, career-longevity or double-double projects, not steals props |
| VinceDiR/Prop_Betting_Regression_Project, ejjlittle/ev-betting-model, mmyoung77/betModel, kpundhir/Prop-Model, loganleewall/arbitrage-model, rissicay/nba-betting-model, DMO-CS/ParlayML, others from "nba prop betting model" | various | various | 2022-2026 | meta | PASS | Generic prop projectors, older or ROI-framed; no steals strength evidence in descriptions |
