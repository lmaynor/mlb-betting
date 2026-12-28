# INVENTORY: MOD-28 comb (mod-stl-v2, NBA player steals count model)

Combed 2026-12-27 by a Sonnet comb worker, read-only, through the shared throttled helper. Nothing cloned, nothing run, no owner contacted. Star counts, license and last-push are the GitHub API fields at the time of the search. Verdicts: BORROW-IDEA (a named construction or protocol worth reimplementing), WATCH, PASS, REJECT.

## 1. Query record

Repo searches (14 budgeted, 14 run):

| # | Query | Result |
|---|---|---|
| R1 | nba steals prediction | 3 repos, none a prop model (MVP regression, rookie draft steals, a React app) |
| R2 | nba steals prop | 0 results |
| R3 | nba player props brier | 0 results |
| R4 | nba player props calibration | 9 repos (main prop-model cluster) |
| R5 | nba props walk-forward | 16 repos (largest cluster) |
| R6 | nba steals model | 6 repos, all draft/rookie/plus-minus analyses, none a steals prop model |
| R7 | nba player props log loss | 0 results |
| R8 | nba prop negative binomial | 1 repo (GradyO21/Prop-EV-Calculator) |
| R9 | nba props hierarchical bayesian | 1 repo (RonTonPeso/nba_alpha_prop, already seen) |
| R10 | nba steals blocks poisson | 0 results |
| R11 | nba props CLV | 2 repos (OlisaAsielue, Absinthe-007) |
| R12 | nba props expected calibration error | 0 results |
| R13 | nba player stat negative binomial | 0 results |
| R14 | nba props empirical bayes | 0 results |

Code searches (4 budgeted):

| # | Query | Result |
|---|---|---|
| C1 | steals negative binomial nba | 20 hits; real ones: sportsdataverse-py (two NBA prop files), emets393/new-wagerproof (nba_props_count_model.py), jmattingly30/betdesk, chrisnls/nfl-props, thizzmasta510/nfl-prop-app; the rest are numpy mirrors and noise |
| C2 | nba steals brier score | 20 hits; mostly noise (word lists, unrelated bots); candidates only: tdfarrell/betting-research, KammartA1/NBA-PRA-APP, Rodantmat/Alphadog, Mustafa-ibrar-prog/model-room |
| C3 | steals prop calibration walk-forward | 20 hits; candidates: Rodantmat/Alphadog (NBA calibration program docs), goosewolf98-netizen/nba-props-model, goldsr09/NBA-ML-Player-Prediction, devinhanif/basketball_predictions, Reece236/BOOKER, d-anielcode/NBA-player-stat-forecasting |
| C4 | opponent turnover steals model nba | 20 hits, all noise (R/Rmd teaching repos, DFS notebooks, vocab files, generic data-model docs); nothing steals- or turnover-specific. Names only: ian-whitestone/nba-dfs, csmotherman/nba_player_props (data blueprint), jpbanquicio16/fantasy-pick-sim (model card); none opened |

Plain observation: no repo surfaced on any steals-specific query. Every steals-capable construction found sits inside a general NBA prop stack. R2, R3, R7, R10, R12, R13, R14 returned zero hits because GitHub repo search ANDs terms; the metric vocabulary rarely appears in repo descriptions for this market.

## 2. Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | BORROW-IDEA | Only repo with steals inside a documented prop model: per-minute rates shrunk toward minutes-and-role tiers with k fitted by CRPS, NB dispersion per stat (stl included), pace factor, recent-window mixture, held-out checks with clustered bootstrap SEs. Docstring-level claims; code read in two files only. |
| emets393/new-wagerproof | 0 | none (default copyright) | 2026-12-28 | BORROW-IDEA (ideas only) | `research/bball-odds/nba_props_count_model.py`: Poisson vs NB vs empirical-bucket pricing of steals/blocks near the half-point line, dispersion fit on train residuals only, rolling-origin refits. Graded in ROI vs blind-under at real T-60 prices, not LL. Rest of repo is an app. |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | WATCH (harness idea) | NB regression plus empirical-Bayes player effects (points only). Candid results: 631 lines, blended LL 0.68990 vs market 0.69237, says not proof of an edge, blend weight 0.87 on the market. Market-blend is doctrine-incompatible as a model. Holdout CRPS table with a naive baseline is a good disclosure pattern. |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | WATCH (data fact only) | Capture-only repo (Odds API, Kalshi, Polymarket snapshots). Its decisions.md records KXNBASTL (steals) 87 open markets and 2 with volume on 2026-10-25, and that no sportsbook steals line was captured. A single-snapshot observation, relevant to our Dec 15 liquidity gate. No model. |
| johnshun001/nba-props | 0 | none | 2026-09-09 | REJECT | Points/rebounds/assists only; README says it produces no bets, database holds one day of odds, calibration gates closed. No evidence. |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | REJECT | Points/rebounds/assists, compares to Kalshi mid, "no edge claims". Hierarchical Bayes + XGBoost, no steals, no published scores in the README. Compares posteriors to market prices (benchmark use only). |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | REJECT | Source private; headline 75.9% hit rate, +38% ROI on 632 wagers selected by a bin policy after viewing deciles. Flattering metrics, selection on the evaluation, implausible. Points and assists only. |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | REJECT | Game-line focus; README states closing-line calibration is not done for totals. Player-prop section not read (README fetch capped). |
| Syrreall/nba-model | 0 | none | 2026-12-09 | WATCH (honesty only) | Walk-forward, leak-free, reports that its game model loses to the closing line (market LL 0.619 vs model 0.634) and that props are untested against prop prices. Points/rebounds/assists only. No steals. |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | REJECT (not assessable) | README returned empty; only the description claims calibration and walk-forward. No evidence either way. |

## 3. Repos seen in search results, not inspected beyond metadata

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | REJECT | MVP prediction, not props |
| tejaspd/NBA-Rookie-Prediction- | 0 | none | 2017-05-12 | REJECT | Rookie draft analysis |
| SplashCodeNomad/stat-lock-vibe | 0 | Apache-2.0 | 2026-03-06 | REJECT | Betting app UI, no model evidence in description |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | REJECT | Projection model with isotonic calibration; points-oriented, no steals evidence in description |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | WATCH | Description claims probabilistic modelling and calibration; not opened (budget) |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | REJECT | "Trust-aware calibration" product framing; stale |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | REJECT | DFS analytics product |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | WATCH | Outcome-distribution pricing engine; not opened (budget) |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | REJECT | Stale, EV engine |
| Roho9/nba-props | 0 | none | 2026-11-26 | REJECT | Minutes x rate dashboard, "stress test" framing; not opened |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | REJECT | Generic walk-forward pipeline; license unclear; not opened |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | REJECT | NFL/NBA MVP platform |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | REJECT | XGBoost over/under classifier |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | REJECT | "64% win rate" headline |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | REJECT | PrizePicks ML pipeline; win-rate framing |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | REJECT | Trading bot, not a model |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | REJECT | Generic |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | REJECT | Parlay engine |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | REJECT | Points only |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | REJECT | Research bot on Actions, product |
| SamHo33/NBA, SamHo33/nba-draft-analysis, Sameer-13/Predicting-Career-Longevity-for-NBA-Rookies, LiamSzymonski/NBA-Plus-Minus-Investigation, dhruvubh/JordanPooleLogisticRegression (GPL-3.0), vyabor/Does-a-Basketball-Player-in-his-prime-Play-More-Than-Others- | 0 each | mixed | various | REJECT | Not prop models |

Code-search repos noted, not opened: Rodantmat/Alphadog (NBA calibration program docs, 2026-12-01), goosewolf98-netizen/nba-props-model (calibration_report.py), jmattingly30/betdesk (props_backtest.py), chrisnls/nfl-props (v2_nba.py), KammartA1/NBA-PRA-APP, tdfarrell/betting-research, devinhanif/basketball_predictions (prereg doc on market-anchored props; market-anchored means doctrine-incompatible as a model), goldsr09/NBA-ML-Player-Prediction, Reece236/BOOKER (RAPM forecast props), d-anielcode/NBA-player-stat-forecasting. Each is a WATCH-by-name only: none were fetched, so no grade is given. lmaynor/mlb-betting (our own repo) also surfaced in C3 and was ignored.
