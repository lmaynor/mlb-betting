# Inventory - MOD-53 comb (NFL First TD scorer), 2026-12-27

Helper: shared throttled cached read-only GitHub helper. Stars, license (API field) and last push are as the helper returned them on 2026-12-27; "unk" means the metadata call was not made (repo seen only as a search hit).

## Query record

Repo searches (14):
1. nfl first touchdown
2. first touchdown scorer model (0 results)
3. first td scorer prediction (0 results)
4. nfl touchdown scorer brier (0 results)
5. first touchdown scorer nfl
6. first touchdown scorer
7. first td scorer
8. nfl first td model (0 results)
9. anytime touchdown scorer model (0 results)
10. nfl touchdown scorer prediction
11. first scorer nfl odds
12. first scorer model calibration (0 results)
13. nfl touchdown log loss (0 results)
14. nfl anytime td

Code searches (3):
1. first touchdown scorer brier (mostly noise; 3 relevant hits)
2. first_td_scorer (hits are paths only; 5 relevant repos, none opened)
3. anytime touchdown nfl calibration (0 results)

Metric-term queries (brier, log loss, calibration) returned almost nothing for this market: the field does not advertise strength metrics.

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---:|---|---|---|---|---|
| ethanlee1276/App (docs/FIRST_TD_RESEARCH.md) | 1 | none | 2026-12-28 | doc read | IDEAS ONLY, borrow 1-3 | Only real first-TD study; team stage uses implied points (market input, doctrine flag); volume-weighted share finding and weather null are the borrows; no market grading of player model |
| anthonygombos7-stack/NFL-TD-Model | 0 | proprietary (LICENSE read; API NOASSERTION) | 2026-12-28 | README, tree, model_report.json | PASS, watch | Anytime TD walk-forward 2016-26 with log loss and calibration, weak baselines, Vegas and book prices as inputs; first-TD only as a sim by-product; no code usable |
| CHZN1/nfl-anytime-td-model | 0 | MIT | 2026-10-03 | README, tree | PASS | Good leakage and holdout discipline, prospective grading; reports ROC-AUC and PR-AUC only; anytime not first TD |
| sports-data-hq/nfl-props-backtest | 0 | MIT | 2026-12-07 | README, tree | PASS | Descriptive calibration of closing props, one season, hindsight sample of 126 players; not a model |
| mleopold2/td-edge-analytics | 0 | none | 2026-12-23 | README, tree | PASS | One-line README, three files, nothing to grade |
| akursar1107/nfl-first-td-analyzer | 1 | none | 2025-11-28 | README (subdir), tree | PASS | Historical hit-rate EV scanner against Odds API prices, no evaluation, price as input |
| AndyGiorgio/NFLTouchdownPredictions | 0 | none | 2025-05-23 | README, tree | PASS | Per-position logistic on season totals (leakage-prone), anytime not first TD, compared with Vegas, tracked in sheets |
| nishmeh/nfl-touchdown-prediction-ml | 1 | none in API (README says MIT) | 2026-01-10 | README, tree | PASS | Market prices as features, accuracy "expected" not measured |
| nntrn/nfl-nerd | 42 | none | 2021-09-07 | README, tree | PASS | ESPN scraper and stats page, description says betting first TD but no model |
| brentonsummers/NFL-First-TD-EDA | 0 | none | 2021-12-12 | README, tree | PASS | Class EDA project, no model or metrics |
| trose6/NFL-predictive-modeling | 0 | none | 2025-10-30 | README, tree | REJECT | First-down-or-TD play success, not a scorer model |
| devarshh/nfl-prop-model | 0 | none | 2026-11-12 | touchdowns.py docstring only | PASS | LightGBM Poisson anytime TD plus game sim giving first TD; Vegas-implied-points feature; not graded here |
| williamtong21-netizen/nfl-edge-board | 0 | none | 2026-12-28 | firsttd.py head only | REJECT | First-TD chance derived from anytime-TD prices and implied team totals (market-derived); 4-week Kalshi backtest |
| RyanSavoia/NFL-anytime-TD-team-analysis | 0 | none | 2025-10-02 | search hit only | not opened | Team TD projections |
| jdc141/nfl-picks | 0 | none | 2026-10-26 | search hit only | not opened | Weekly parlay picks site |
| lsteellm29-coder/nfl-predictor | 0 | none | 2026-09-21 | search hit only | not opened | Win probability plus anytime TD vs Vegas lines (market-input) |
| chatbotlpsg/PYTHON_NFL_Anytime_TD_Scorer_V2 | 0 | none | 2026-10-14 | search hit only | not opened | No description |
| JFields83-code/fields-field-report | 0 | none | 2026-12-28 | search hit only | not opened | Weekly anytime TD leaderboard |
| daboli69/going-long | unk | unk | unk | code hit only (research/prop-lines/td_live_and_firsttd.py) | not opened | Possible first-TD file; worth a later look |
| rikko1012/grader | unk | unk | unk | code hit only | not opened | Prop grading and listed-defense code; probably a grader, not a model |
| hashzxm/NFL | unk | unk | unk | code hit only (1TD.py) | not opened | Possible first-TD script |
| jviola1019/nfl_weekly_simulation | unk | unk | unk | code hit only (props/touchdowns.R) | not opened | NFL simulation with TD props |
| bighauss/Sportsedge | unk | unk | unk | code hit only (research/nfl_usage_props/shared_td_allocation.py) | not opened | Possibly a shared TD allocation idea relevant to Stage B; first candidate for a deeper look |
| yashwantbalaji3/gametimepicks | unk | unk | unk | code hit only (sim-v2/coherence.mjs) | not opened | NFL simulator coherence module |
| Raku/examples, envato/zxcvbn-ruby, AI4LIFE-GROUP/SpLiCE, others in code-search noise | - | - | - | - | REJECT | Word-list and unrelated matches from the code search; not NFL |

Not opened in the brief budget (to look at first on a future sweep): bighauss/Sportsedge (shared TD allocation), daboli69/going-long, hashzxm/NFL.
