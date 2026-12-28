# Inventory - MOD-57 comb (NFL receiving yards, thick two-part build), run 2026-12-27

Read-only public inspection through the shared throttled cached GitHub helper (GET only). No clone, nothing run, no owner contacted. Stars, license (API SPDX field; "none" = no license, default copyright), and last-push dates are as returned by the search API on the run date. Metrics quoted below are README or docs claims by the repo authors, not anything we verified.

## Query record

Repo searches (12 of a 14 budget):

| # | Query | Result |
|---|---|---|
| 1 | nfl receiving yards model | 5 repos (all listed below or rejected) |
| 2 | receiving yards prop | 3 repos |
| 3 | nfl player props brier | empty |
| 4 | nfl prop calibration | 5 repos |
| 5 | receiving yards log loss | empty |
| 6 | nfl props walk-forward | 6 repos |
| 7 | nfl target share model | 1 repo |
| 8 | nfl player props prediction | 14 repos |
| 9 | wr receiving yards prediction | empty |
| 10 | nfl negative binomial props | empty |
| 11 | nfl player props devig | empty |
| 12 | nflverse prop model | 3 repos |

Code searches (3 of a 4 budget):

| # | Query | Result |
|---|---|---|
| C1 | receiving_yards negative_binomial nflverse brier | supremedean/PBP-data (sim/backtest/props.py, sim/tests/test_grading.py), lmaynor/mlb-betting (our own test file; ignored) |
| C2 | target_share receiving_yards walk-forward log_loss | 7 repos: curtisdearing/tailstail, curtisdearing/fablesfable, austi20/nfl-prop-predictor, k6iith/keifpicks, kevinsigey/NFL_Predictor, Chrishamie141/nbastat, Cbosugobux/NFL_Props |
| C3 | devig prop receiving yards calibration | 20 hits, 15+ repos, by file path only; leads: micahp/legendarypicks (backend/grade_nfl_prop_probabilities.py, docs/RESULTS-nfl-prop-baseline-2026-10-16.md), jayhen225/Vig (parlay/pipeline/run_prop_backtest_v2.py), seidcubro/priorline, cameronlaxton/SportsAssistantK7 (calibration toolkit doc), travist6983/proplab (already inspected). Others are app shells (DVKBets, Trivia-Predictions, reeve25/FantasyFootball, derekj987/Stat-Seer, jeremykim662/Memento-Mori, hudsondavis13/hjd-predictor). |

Many empty repo-search results are the expected effect of GitHub's AND-ing of terms with the metric vocabulary (brier, log loss); the field that reports strength usually does so in prose, which is why the cross of market words with "calibration" and "walk-forward" surfaced more than the metric-first terms.

## Inspected in depth (10): README read; tree read for 4; named docs file read for 3 (plus one long README)

| Repo | Stars | License | Last push | Evidence read | Verdict |
|---|---|---|---|---|---|
| anaborne/kalshi-prop-calibration | 0 | MIT | 2026-09-23 | README | Not a model for us (forecast vs Kalshi mid-quote, NFL+NBA props, pre-registered). Best-graded item in the set. Process and grading borrows (two-sided-quote partition, gate-vs-edge separation). Null result, published as null. |
| mega-byte2600/nflprops | 0 | MIT | 2026-12-08 | README, tree, docs/BML_LOOP.md | Pass as a model. Process borrow: per-leg PIT diagnostic. Authors publish that raw per-player gamma fits on receiving yards are NOT calibrated (README claim; leakage-free train <2022, test 2022-23) and that partial pooling was mixed. No market comparison. |
| sports-data-hq/nfl-props-backtest | 0 | MIT | 2026-12-07 | README | Not a model. Descriptive closing-price audit, 2025, 126 hindsight-picked players, 950 receiving-yards player-games. Useful anchor numbers (claims) and the mean-vs-median lean. Self-labels "description, not a strategy." |
| CrispyMcCann/nfl-calibration | 0 | none | 2026-11-26 | README | Not a model; a manual preregistered forecasting log scored by Brier vs de-vigged market, with an edge regression on [market_p, edge]. Prefers volume (receptions) over yards as the predictable target. Process-only; unlicensed so ideas only. |
| ShivamZal/nfl-analytics | 0 | MIT | 2026-12-27 | README, tree, docs/model_evaluation_results.md | Pass as a model. Honest walk-forward report with paired week-block bootstrap CIs; shows the de-vigged-line game model beating all stats-only models; props graded only vs hit-rate baselines (no market, no odds key by default). Process confirmation. |
| MirageGiri/SportsProps | 2 | none | 2026-08-26 | README, tree, docs/PROGRESS.md | Pass. Closest in architecture to our two-part design (usage x simulated team volume), but grades props by PIT mean and interval coverage only (weak, not price-at-line), contains src/blend_market.py (market-blend flag), no license. Game-side ROI -6 to -9.5% published as a negative. |
| travist6983/proplab | 0 | none | 2026-11-04 | README, tree | Pass. Usage x efficiency with NB / Poisson families, two-way opponent ridge, per-stat walk-forward calibration; no market grading seen. Self-reports matchup effects remove only 1 to 3% of squared error on receiving stats (claim). Unlicensed. |
| stevopotpie/gridline | 1 | none | 2026-12-28 (API date, one day past the run date; a timezone artifact, not verified) | README | Pass. Game spread and total model; "Vegas line plus adjustments" variants use the market as an input (doctrine-incompatible as a model); factors chosen on the same seasons that graded them (author admits); player props not graded against the market in the README. Unlicensed. |
| wil-maltby/bayesian-models | 0 | MIT | 2026-12-04 | README (14,000 chars) | Pass. Bayesian Gamma GLM, next-game WR receiving yards, top-30 receivers, train 2022-23 test 2024. Spread and total are inputs (market features; doctrine flag). OOS MAE 32 vs response SD 40 (claim); never graded against a line's price. One illustrative example only. |
| andy5180/NFL-Receiving-Yards-Prediction-Model- | 0 | none | 2026-12-20 | README | Reject. Season-level regression of receiving yards on same-season targets, receptions, first downs, TDs (outcome-contemporaneous predictors, not forecasting); RMSE 41 vs 200 null is not evidence. Class-project talk. |

## Seen in search results, not inspected in depth (rejects and leads)

| Repo | Stars | License | Last push | Verdict and reason |
|---|---|---|---|---|
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | README fetch returned 404 (renamed, private, or removed after indexing). Description claims calibrated NBA+NFL props with walk-forward. Unverifiable. |
| supremedean/PBP-data | n/a | n/a | n/a | Lead from code search C1: sim/backtest/props.py and sim/tests/test_grading.py suggest a simulator with a props grading harness. Not inspected (10-repo cap). Worth a look if a later comb is commissioned. |
| kevinsigey/NFL_Predictor | n/a | n/a | n/a | Lead from code search C2: src/nfl_predictor/models/receptions_zinb.py, a zero-inflated NB receptions model, i.e. the volume leg. Not inspected. |
| MaddocksJ27/NFL-Market-Efficiency | 2 | none | 2026-09-08 | Empirical market-efficiency study across six seasons (description). Not inspected; game-market focus. |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | NFL/NBA projections, edge and parlay engine, app. Product, not evaluation. |
| LeSingh1/edge-nfl | 1 | MIT | 2026-06-07 | Prop projection with isotonic calibration and EV; likely trains toward lines. Not inspected. |
| zkaner/nfl-intel | 0 | MIT | 2025-10-07 | Contextual predictions app; stale. |
| rahulrajadm/nfl-bet | 0 | MIT | 2026-09-10 | Pick'em app; product. |
| auhl22/IntroToProgramming-Final | 0 | Apache-2.0 | 2025-12-14 | Course project betting calculator. |
| hakimtouri/player-prop-analyzer | 0 | none | 2025-10-15 | Visualization tool vs lines. |
| kingyoyo/nfl-prop | 0 | none | 2025-05-12 | Stale, no evaluation signal. |
| nikhilchandrashaker/NFL_CPR | 0 | none | 2026-11-01 | Catch point rate stat; not a prop model. |
| NickWolfe2/NFLDraft25-RB-Projection-Model | 0 | none | 2025-06-04 | Rookie RB career projections; off-market. |
| lindsayread/NFL_Rookie_Running_Back_Yards | 0 | none | 2020-09-23 | Stale, linear regression, off-market. |
| dylanrivas505/CS491-nfl-player-prop-prediction | 0 | none | 2025-12-03 | Course RL project. |
| KevinBrumaghin/HitRateBets, diegovizc05/AceParlayAssistant, buildingbridgeskj-cyber/dion-nfl-picks, hatpat10/__nfl-betting-model-v1, slamfuture17-pixel/edgeline-fair, wolffx242/WolfSportsAI, justinj8/ai_football_predictor, hudsondavis13/hjd-predictor, JeremyHam/sports-predict | 0-1 | mostly none | 2025-2026 | Hit-rate pick sites and app shells; descriptions show no walk-forward or market-graded evaluation. Rejected on description alone. |
| curtisdearing/tailstail, curtisdearing/fablesfable, austi20/nfl-prop-predictor, k6iith/keifpicks, Chrishamie141/nbastat, Cbosugobux/NFL_Props | n/a | n/a | n/a | Code-search hits only (file paths); not inspected. |

Leads not inspected because the 10-repo depth cap was reached, in the order a later comb should take them: (1) micahp/legendarypicks, whose file names (a prop-probability grading script and a dated NFL prop baseline results doc) suggest it grades prop probabilities; (2) jayhen225/Vig prop backtest pipeline; (3) supremedean/PBP-data sim/backtest/props.py; (4) kevinsigey/NFL_Predictor receptions_zinb.py; (5) cameronlaxton/SportsAssistantK7 calibration toolkit doc. Stars, license, and dates for these were not collected (code search returns paths only).
