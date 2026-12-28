# Inventory - MOD-55 (nfl-passing-engine) comb, 2026-12-27

All via the shared throttled cached read-only helper (GET only). Stars, license (API field; none = default copyright), last push (UTC dates as the API returns them; some read 2026-12-28 against a local 2026-12-27) as seen at run time.

## 1. Query record

### Repo searches (14)

| # | Query | Results |
|---|---|---|
| 1 | nfl passing yards brier | 0 |
| 2 | nfl passing yards calibration | 0 |
| 3 | nfl quarterback prop model | 0 |
| 4 | nfl player props walk-forward | 6 |
| 5 | nfl passing yards log loss | 0 |
| 6 | nfl qb simulation passing | 0 |
| 7 | nfl completions attempts model | 0 |
| 8 | nfl interceptions prediction model | 0 |
| 9 | nfl passing touchdowns model | 1 |
| 10 | nfl player props CLV | 2 |
| 11 | nfl prop betting model | 17 |
| 12 | quarterback passing yards prediction | 0 |
| 13 | nflverse passing yards model | 3 |
| 14 | nfl negative binomial passing | 0 |

Note: repo search ANDs terms, so the metric-term crosses (brier, log loss, calibration) mostly returned nothing; empty lists are real empties, not errors.

### Code searches (4 attempted)

| # | Query | Result |
|---|---|---|
| C1 | passing_yards brier_score nfl | 20 hits, scanned by path only (see section 3) |
| C2 | negative binomial pass attempts nfl | 20 hits, mostly R documentation noise; 2 football-relevant paths noted |
| C3 | nfl passing_yards walk-forward calibration ECE | first run refused (HTTP 429, shared rate limit); one delayed retry returned 20 hits, scanned by path only (see section 4) |
| C4 | nfl interceptions log loss walk forward | first run refused (HTTP 429); one delayed retry returned 20 hits, nearly all vocabulary files (noise) |

## 2. Repos inspected (metadata, README, tree)

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| ShivamZal/nfl-analytics | 0 | MIT | 2026-12-27 | README, tree, docs/model_evaluation_results.md | Process borrow (baseline-floor table, paired week-block bootstrap) | Honest generated results with naive baselines in every row; props never graded against book prices; 5 days old |
| zacarywebb/nfl-betting-model | 0 | MIT | 2026-09-18 | README (read twice, ~12k chars), tree | Diagnostics borrow (PIT table, dropbacks vs attempts); incompatible as a model | Market-anchored game script; pass_yards PIT sd 0.312 / cov 0.730, pass_att disabled as overconfident (claims) |
| bradstoner06-arch/qb-passing-yards-model | 0 | none | 2026-11-21 | README, tree | Pass; low-attempt-games idea only | XGBoost with Vegas total/spread inputs (doctrine flag); synthetic-line calibration; one season; no license |
| MirageGiri/SportsProps | 2 | none | 2026-08-26 | README, tree, docs/PROGRESS.md | Pass; closest construct, ideas only | Possession Monte Carlo, walk-forward 2018-2025 for receiving/rushing; game side lost to closing lines and says so; passing-prop numbers not shown; no CLV |
| stevopotpie/gridline | 1 | none | 2026-12-28 | README, tree | Pass; one negative result | Models start from Vegas number; selection on grading seasons admitted; penalties-passing-yards finding |
| travist6983/proplab | 0 | none | 2026-11-04 | README, tree | Pass | Usage driven by market implied totals; PIT/Brier backtest per stat; matchup effect 1-3% of squared error |
| MaddocksJ27/NFL-Market-Efficiency | 2 | none | 2026-09-08 | README (~12k chars), tree | Pass as model; market-structure evidence | Descriptive study of lines and 2023-25 closing prop prices; passing yards cross-book median gap 6, skew +0.03; self-described underpowered |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | metadata, tree (README not found) | Pass (unreadable) | Tree shows nfl model-vs-lines evaluation files; claims could not be read |
| Harrisoneller/NFL_Analytics | 0 | none | 2026-05-19 | metadata, README | Reject | README one sentence; code-search hit only |
| Chrishamie141/nbastat | 0 | none | 2026-11-06 | metadata, README, one registry JSON | Reject | Product shell, demo data; registry shows game-cluster bootstrap but on 16 games from one training season, log loss 0.81 vs 1.73 baseline |

## 3. Repos seen only in search results (not inspected beyond description)

Stars / license / last push / description as the search returned.

| Repo | Stars | License | Pushed | Query | Verdict and reason |
|---|---|---|---|---|---|
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | 4 | Reject: NFL/NBA projections plus edge and parlay engine MVP; no strength evidence in the description |
| hudsondavis13/hjd-predictor | 0 | none | 2026-12-03 | 10, 11 | Reject (not inspected): Elo plus prop projections, backtested per description; one-author tracker; candidate for a future sweep |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | 10 | Reject: DraftKings research bot on Actions; no strength evidence |
| haresh38/NFL-Players-Predicting-Passing-Touchdowns | 0 | none | 2024-07-12 | 9 | Reject: random-forest classifier class project, stale |
| scp127canal-lang/nfl-prop-model | 0 | none | 2026-12-22 | 11 | Reject: "NFL Betting Interface" |
| tylerippolito1104/nfl-prop-model | 0 | none | 2026-10-07 | 11 | Reject: R prop model, no evaluation described |
| Nicowirz/nfl-props | 1 | none | 2026-09-25 | 11 | Reject: no evaluation described |
| notsmrt/NFL-prop-model | 0 | none | 2026-11-16 | 11 | Reject: no evaluation described |
| hatpat10/__nfl-betting-model-v1 | 1 | none | 2025-10-29 | 11 | Reject: stale, no evaluation described |
| Algovisiontrading/nfl-props-ev | 0 | none | 2026-11-14 | 11 | Reject: EV dashboard, "model estimates" |
| MileHighRips/nfl-betting-hub | 0 | none | 2026-11-10 | 11 | Reject: betting hub with live ESPN data |
| kingyoyo/nfl-prop | 0 | none | 2025-05-12 | 11 | Reject: stale, generic |
| gridiron-numbers/gridiron-numbers.github.io | 0 | none | 2026-12-28 | 11 | Reject: dashboard of picks and results |
| khadile/key-number | 0 | none | 2026-12-27 | 11 | Reject (not inspected): NFL models and board; no strength evidence in the description |
| methrubandara/parlay-cooker | 3 | none | 2026-01-13 | 11 | Reject: parlay combiner, not a model |
| Thefreatbandz/prop-analyzer | 0 | none | 2026-11-18 | 11 | Reject (not inspected): "free transparent model, public paper track record"; candidate for a future sweep |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | 11 | Reject: API profile, not a model |
| Chuol10/Passing-Yards-vs-Rushing-Yards-impact-on-NFL-Scoring | 0 | none | 2025-07-07 | 13 | Reject: team-level linear model, wrong target |
| nikhilchandrashaker/NFL_CPR | 0 | none | 2026-11-01 | 13 | Reject: a catch-point-rate metric, not a prop model |

## 4. Code-search hits noted by path (not opened)

C1 hits (20): sportsdataverse/sportsdataverse-py (nfl projection/prediction constants), gregoryharper84-ship-it/WOW-Dashboard (train_nfl_props.py), Harrisoneller/NFL_Analytics (nfl_projections_sim.py; inspected, rejected above), AkulAggarwal2/NFL-Performance-Predictor, bware7/capstone-nfl-game-predictor, Chrishamie141/nbastat (research_nfl_player_prop_v4.py and others; inspected, rejected), benyetra/YetAI (qb_ou_classifier.py), jmjohnson3/jmjohnson3, Cbosugobux/NFL_Props, kevinsigey/NFL_Predictor, archangebassa/prizepicks-correlation-ml, crzonca/NFL-Prediction, Liam0376/gridiron-analytics (scripts/backtest_props.py), chaselekivetz/nfl-prediction-dashboard, mattleonard16/nflalgorithm, jviola1019/nfl_weekly_simulation. None opened beyond the two nbastat items; names suggest per-repo hobby projects, with Liam0376/gridiron-analytics (a props backtest script) and benyetra/YetAI (a QB over/under classifier) the two worth opening on a future sweep.

C2 hits (20): almost entirely R-language documentation (NEWS files, R source) because "negative binomial" matched R changelogs. Two football-relevant paths: austi20/nfl-prop-predictor (docs/plan.md) and 94924676jp-a11y/Nfl (NFL_DECISION_LEDGER.md); neither opened. Also bcongelio/nfl-analytics-with-r-book (a book, not a model) and MatthewSheridan/Stat_139_Project (a class project).

C3 hits (20, after one delayed retry): Mustafa-ibrar-prog/model-room (modeling/research/2026-11-nba-replay-nfl-opportunity/nfl_vol.py), mattleonard16/nflalgorithm (utils/nfl_sigma.py; docs/plans NFL reliability and accuracy plan), bighauss/Sportsedge (research/prop_variance/fit_nfl_prop_variance.py), sawjoshuakyi/josh_test_desk (scripts/backtest_nfl.py), dezzeyraglin-sudo/Lyrid (nfl schema and backtest.mjs), thizzmasta510/nfl-prop-app (nfl_hit_chance_backtest.mjs), flychico/lydiaslab (backtest-nfl-props.js), micahp/legendarypicks (grade_nfl_prop_probabilities.py), metaylor0909/pickboard (pipeline/nfl.py), GoSteelers88/sports-betting-trends, yashwantbalaji3/gametimepicks (forward-player-props-share-level.mjs), wizard-ron17/dong-tool, cev64/mlev (sports/nfl/models.py), kevinsigey/predictor-hub (research note on NFL/CFB model gaps), plus repeats (sportsdataverse-py, nbastat, AkulAggarwal2, jmjohnson3). None opened. Most promising for a future sweep: bighauss/Sportsedge (prop variance fit, relevant to the row's too-tight distribution defect) and mattleonard16/nflalgorithm (sigma utility and reliability plan).

C4 hits (20, after one delayed retry): nearly all vocabulary and text files from unrelated NLP repos (noise); one football-adjacent log, PseudoOzone/football-ml (LEARNING_LOG.md), not opened. No usable interceptions-specific hit.

## 5. Not combed

Fantasy-football projection repos (different target), game-level win-probability repos (other rows), and NBA/NHL analogues. The sweep stopped at the budget: 14 repo searches, 4 code searches, 10 repos inspected.
