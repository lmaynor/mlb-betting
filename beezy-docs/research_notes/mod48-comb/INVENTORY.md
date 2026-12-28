# Inventory: MOD-48 (NBA double-double / triple-double) comb, 2026-12-27

Stars, license (API field; "none" = no license, default copyright; NOASSERTION as returned) and last push are API values read 2026-12-27 through the shared cached helper. A last push of 2026-12-28 is an API date artifact. Grades are for MOD-48 as a double-double / triple-double probability model, per `REPORT.md`.

## 1. Query record

Repo searches (14 of 14 budget):

| # | Query | Result |
|---|---|---|
| 1 | nba double-double prediction | 0 repos |
| 2 | double double brier | 1 repo (anamankev/brier, prediction-market exchange, unrelated) |
| 3 | nba triple-double model | 2 repos (carlo88uy, timop26) |
| 4 | nba double-double calibration | 0 repos |
| 5 | triple double log loss | 0 repos |
| 6 | nba player props brier | 0 repos |
| 7 | nba double double | 19 repos (API wrappers, podcasts, n-back apps, two predictors) |
| 8 | nba triple double | 8 repos |
| 9 | double-double predictor | 1 repo (dhruvubh/JordanPooleLogisticRegression) |
| 10 | nba props walk-forward | 13 repos |
| 11 | nba props calibration | 11 repos |
| 12 | nba player props model | 20 repos |
| 13 | nba monte carlo player stats | 6 repos |
| 14 | nba prop betting clv | 0 repos |

Code searches (4 of 4 budget):

| # | Query | Notable hits |
|---|---|---|
| 1 | double_double brier | Rodantmat/Alphadog (nba/ calibration scripts), supremedean/PBP-data (nba/REPORTS.md), Rithvik09/NBA-Player-Props-Analyzer, cooperross399/cbb-betting-lab |
| 2 | triple_double calibration | d-anielcode/NBA-player-stat-forecasting, Rodantmat/Alphadog, lenoirmath122-dev/nba-pronos, Keyvaniath/bpleone-betting |
| 3 | player_double_double odds | bgoldman22-code/NBA-DDTD-RESEARCH (`ddtd/utils-odds.mjs`), bgoldman22-code/RRMODEL, kailutherking/sharpstats-pro, and about 15 odds-client repos |
| 4 | double_double log_loss | no results returned |

Note: the lenoirmath122-dev DD script surfaced only through the "triple_double calibration" code search; NBA-DDTD-RESEARCH surfaced only through the "player_double_double odds" code search.

Follow-up reads (cached helper, not searches): repo metadata, README, tree for the repos below; files named in the report.

## 2. Inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| bgoldman22-code/NBA-DDTD-RESEARCH | 0 | none | 2026-06-01 | Pass; corroborating failure record (B3) | Only DD/TD-dedicated research repo found. Copula, GB classifier. Own audit files disclose a realized-minutes leak, invented backtest odds, DD overconfidence from the 40% band up and TD overconfidence at 74-95%. No de-vigged market baseline. |
| lenoirmath122-dev/nba-pronos | 0 | none | 2026-12-27 | Pass | RF DD/TD classifier, single 80/20 temporal split, log loss and Brier vs a constant-rate baseline, bucket reliability table; no market; no numbers read; code note that class balancing broke calibration. |
| carlo88uy/NBA-Triple-Double-Prediction | 0 | MIT | 2025-12-15 | Reject | LR and XGBoost with undersampling, class weights and F1-optimized thresholds; ROC and classification reports; no proper scores in README, no baseline, no market. |
| timop26/triple-double-predictor | 0 | none | 2025-12-24 | Reject | In-game triple-double predictor (live state), not pregame; no README; evaluation unseen. |
| supremedean/PBP-data | 0 | none | 2026-12-28 | Pass; diagnostics borrow (B1) | Possession simulator; Brier vs DraftKings on 26,966 props; no edge, raw probabilities overconfident; interval-coverage check; market-conditioned scores and market blend (doctrine-incompatible as a model); no DD prop in its ten. Three days old. |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 | Pass; contingency idea (B4) | MLB engine with an NBA folder; walk-forward monthly SHIFT / PLATT / QUAD recalibration study lists double_double; stored probability's inputs unverified (may use market). About 1 GB. |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | Pass | Capture pipeline (lines, Kalshi, Polymarket), not a model; decisions file: Kalshi 2D/3D series nearly untraded on 2026-10-25 snapshot. |
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | Pass; process borrow (B2) | Pre-registered null vs Kalshi mid-quote on NFL and NBA props; one-sided mid-quote artifact flips a skill-score sign; no DD market. |
| eduardo00-fv/nba-props-model | 0 | NOASSERTION | 2026-08-17 | Pass; minutes-ablation idea (B3) | Write-up only (code private). XGB + Monte Carlo + Platt on pts/ast/reb/3pm; in-sample calibration admitted; true-minutes feature would be a leak (+0.09% causal). No DD. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | Pass | Pooled quantile ensemble for pts/reb/ast, shift(1) leakage control, fail-closed gates; MAE only; no odds data of size; no DD. |

## 3. README-level screens (not counted in depth)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Syrreall/nba-model | 0 | none | 2026-12-10 | Pass | Game-level and prop models, walk-forward; its own table says the model does not beat the closing line (market log loss 0.619 vs model 0.634, claim); props not graded against prop prices; no DD. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | Pass | Points/rebounds/assists vs Kalshi mid, "no bets, no EV claims"; Brier reports in docs (not read); no DD. |

## 4. Seen in search results, metadata only (no README read or README absent)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | Reject | Single-player DD logistic model in R; GPL; stale. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Pass (unread) | NBA/NFL prop engine, walk-forward claim in description; README 404; no DD seen. |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | Pass (unread) | 3 KB stub; README 404. |
| johnshun001 co-hits in search 10-12: Roho9/nba-props, rnsapountzis/nba-player-props-ml-pipeline, Harry-0507/player-props-platform, ron2k1/courtside-showcase, Arxv15/NBA-Analytic-Pipeline, Shrey6876/nba-quant-engine, akshatg10104/prizepicks-ml, pstep03/nba-prop-model, TarunKrishnan6/Apex_Court | 0-1 | mixed (none, MIT, NOASSERTION) | 2026-03 to 2026-12-23 | Pass (unread) | Points/rebounds/assists prop projectors by description; no DD in the description; not opened (depth budget). |
| LeSingh1/edge-nba, omedakbari/nba-edge-model, Soskid107/nba-prop-engine, letonny/nba-player-prop-prediction, yuri10101042/ProjetoApostas, sathwikkes/prizepicks-predictor, qacepicks/PropPulse-v1.3 | 0-1 | mostly MIT or none | 2025-11 to 2026-12-09 | Pass (unread) | Calibrated-prop-projection repos from search 11; no DD in description. |
| parlayparlor/nba-prop-prediction-model | 35 | MIT | 2024-12-20 | Pass (unread) | Highest-star prop repo from search 12; averages-based projections; stale. |
| ethanyeany/Triple-Double-Bot, raquelcreis/triple-double-nba-api, Elmostaine95/NBA-double-double, mozdemir24/NBA-API, santos22/tripledbl, kenneththomas/nba_atd, nolasaint/nba-stats, amirjahantab/nba_player_analysis_2000s, patrickhuang94/triple-double, ewolman/nba_data | 0-1 | MIT, Unlicense or none | 2016 to 2025 | Reject | Result lookups, API scripts and descriptive stats; no probability model. |
| igfox/AdvantageOfDoubling, AvivYaish/DoubleNBacksOnTheDime, Dentosal/nback-web, Bkhamilton/TheDoubleDouble (and github.io), specnid0812-cyber/double-dribble-radar, ferolifil/triple-double, kevinpaulconnor/pick-a-double-manual, keenonhh/NBA-Stat-Bot | 0-27 | mixed | 2018 to 2026-12-24 | Reject | Keyword collisions (backgammon doubling, n-back, a podcast, a data lakehouse, a bot). |
| anamankev/brier | 1 | NOASSERTION | 2026-12-26 | Reject | Play-money prediction-market exchange; unrelated to NBA DD. |
| JN-Coding/MonteCar-Ball, Johnson12344/nba-court-sim, y6ctq4cyny-ops/NBA-player-score-prediction, mateja5rov/NBA-player-score-prediction, hamim23z/Ballistic, eduardo00-fv (already above) | 0-1 | none | 2025-11 to 2026-12-07 | Reject (unread) | Season or game simulators and projection toys; no calibration evidence in descriptions. |

## 5. Code-search hits not opened

bgoldman22-code/RRMODEL (`scripts/nba/ddtd/`, the live-site sibling of NBA-DDTD-RESEARCH; revisit if the NBA-DDTD-RESEARCH family is ever sampled again), kailutherking/sharpstats-pro (`simGrading.ts`), Rithvik09/NBA-Player-Props-Analyzer (`scripts/audit_models.py`), d-anielcode/NBA-player-stat-forecasting (MIT, Kalshi calibration study docs), Keyvaniath/bpleone-betting (`calibration_map.json`), cooperross399/cbb-betting-lab (college basketball, out of sport), reidhoch/fastbreak and sportsdataverse/sportsdataverse-py (API libraries), akilatrades/sports-market-maker, chrisnls/nfl-props (NFL, out of sport), and about 15 odds-client repos from code search 3. None had a DD-specific signal beyond the file name hit, apart from those already graded above.
