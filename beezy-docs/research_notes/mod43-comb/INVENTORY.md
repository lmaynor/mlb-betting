# INVENTORY, MOD-43 comb (2026-12-27)

Helper: shared throttled cached GET-only GitHub helper. Stars, license (API SPDX field; "none" = default copyright, ideas only), last push as returned on 2026-12-27.

## Query record

Repo searches (15 run, one over the 14 budget; results of the last were not used):
1. nba three pointers made prediction -> 0 results
2. nba 3pm props model -> 0
3. nba player props brier -> 0
4. nba player props calibration -> 9
5. nba threes prop walk-forward -> 0
6. nba three point attempts negative binomial -> 0
7. nba player props log loss -> 0
8. nba player props walk-forward -> 13
9. nba 3-pointers prop model -> 1
10. nba three pointers prediction -> 1 (HTML dump repo)
11. nba threes over under -> 0
12. nba prop betting CLV -> 0
13. nba player prop distribution -> 6
14. nba three point percentage bayesian -> 0
15. nba prop calibration brier -> 0

Code searches (4):
1. player_threes brier -> 20 hits (Skiru/bet, devinhanif/basketball_predictions, Rodantmat/Alphadog, and others)
2. three_pointers_made negative binomial -> 20 hits (mostly generic prop engines)
3. fg3m calibration walk-forward -> hits incl. devinhanif median-bias doc, danielpcar9/edge-quant, vuthayak/HoopProphet
4. fg3a binomial thinning -> 3 hits (abrahme/nba_functional_analysis, lenoirmath122-dev/nba-pronos, csmotherman/nba_player_props), unopened

## Repos inspected (README and named docs)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| devinhanif/basketball_predictions | 0 | none | 2026-12-04 | Process/diagnostic borrow | Prereg + holdout log + clustered CIs; median-bias diagnosis incl. fg3m; MIDMED statistic; market beat model on props (claim) |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | Pass (minor reference) | Threes via CatBoost, Brier on thresholds not lines, exploratory 93% hit rate on inspected season, no market comparison |
| Roho9/nba-props | 0 | none | 2026-11-26 | Pass (cousin architecture) | Minutes x rate NB; uses spread and market blend (doctrine-incompatible); validation not passed |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | Pass | HistGBR + Gaussian CDF on counts; hand-set thresholds; blend chosen on pooled picks |
| Skiru/bet | 1 | none | 2026-12-25 | Pass as model | Market-blend calibration evidence; tiny dLL; one file read |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Pass | PTS/REB/AST only; no threes; no edge claims |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | Discount | ROI/hit-rate headlines; bin selection on same data; source private |
| johnshun001/nba-props | 0 | none | 2026-09-09 | Pass | PTS/REB/AST; calibration NOT_READY; no evidence |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Pass | Capture-only; no code/data to take; shows KXNBA3PT series exists |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | Pass | Shipped models are PTS/AST/REB; no evaluation |

## Repos seen, not opened (verdict from search description only; unverified)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Reject | README 404, 3 KB repo |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 | Reject | MLB Workers pack; code-search false positive |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | Not opened | Isotonic calibration + EV; generic prop projection |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | Not opened | PrizePicks analytics platform |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | Not opened | Stale; EV engine |
| Syrreall/nba-model | 0 | none | 2026-12-10 | Not opened | Game + props vs lines, walk-forward (claim); could merit a look in a later sweep |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | Not opened | Walk-forward pipeline (claim) |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | Not opened | NFL/NBA projections MVP |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | Not opened | XGBoost over/under |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Not opened | Calibrated NBA/NFL props, walk-forward, Monte Carlo (claim); could merit a look |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | Reject | "64% win rate" headline |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | Not opened | PrizePicks ML |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | Reject | Trading bot |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | Not opened | Generic |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | Not opened | Prediction and parlay engine |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | Reject | Stale Flask API |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | Reject | HTML dump |
| ethanwchen/nba-prop-farmer | 6 | none | 2023-04-13 | Reject | Stale; linear regression Discord bot |
| RShah555/nba-points-predictor | 0 | none | 2026-11-19 | Not opened | Points only (by name) |
| iggym21/EdgeIQ | 0 | none | 2026-04-14 | Not opened | Distribution + EV tool |

Code-search-only repos (paths seen, no depth): danielpcar9/edge-quant, vuthayak/HoopProphet, DevanshDaxini/Sports-EV-Bot, DiegoDeLaVara/nba-edge, itzcole03/A1Betting7-13.2, Jonathan0607/Sports-Statistical-Arbitrage, EdgarParra565/player-performance-forecaster, calebhabesh/courtlens, abrahme/nba_functional_analysis, csmotherman/nba_player_props, lenoirmath122-dev/nba-pronos, and others. Possibly worth a look next sweep: Syrreall/nba-model, vemana05/sports-prop-prediction-engine, calebhabesh/courtlens (has a pre-registration file), Jonathan0607/Sports-Statistical-Arbitrage.
